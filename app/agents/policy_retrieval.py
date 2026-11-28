"""Versioned, in-memory retrieval over explicitly registered policy requirements."""

import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from app.agents.workspace import digest


BGE_NAME = 'BAAI/bge-small-en-v1.5'
BGE_REVISION = '5c38ec7c405ec4b44b94cc5a9bb96e735b38267a'
QUERY_PREFIX = 'Represent this sentence for searching relevant passages: '
DEVELOPMENT_THRESHOLD = 0.65
STOP = {'a', 'an', 'the', 'in', 'and', 'to', 'of', 'with', 'is', 'it', 'for', 'must',
        'what', 'how', 'should', 'can', 'i', 'be', 'this', 'that', 'do', 'does', 'or'}


def terms(text):
    separated = re.sub(r'([a-z])([A-Z])', r'\1 \2', text)
    return [t for t in re.findall(r'[a-z0-9]+', separated.lower()) if t not in STOP]


class BGEEncoder:
    def __init__(self, cache_dir=None):
        import torch
        from transformers import AutoModel, AutoTokenizer

        self.torch = torch
        self.tokenizer = AutoTokenizer.from_pretrained(BGE_NAME, revision=BGE_REVISION, cache_dir=cache_dir,
                                                       trust_remote_code=False)
        self.model = AutoModel.from_pretrained(BGE_NAME, revision=BGE_REVISION, cache_dir=cache_dir,
                                               trust_remote_code=False, use_safetensors=True).eval()

    def encode(self, texts, *, query=False):
        inputs = self.tokenizer([QUERY_PREFIX + t if query else t for t in texts], padding=True,
                                truncation=True, max_length=512, return_tensors='pt')
        with self.torch.inference_mode():
            cls = self.model(**inputs).last_hidden_state[:, 0]
            return self.torch.nn.functional.normalize(cls, dim=-1).cpu().numpy()


@dataclass(frozen=True)
class Rule:
    id: str
    rule: str
    source: str
    source_sha256: str
    section: str
    authority: int
    version: int
    scopes: tuple[str, ...]

    @property
    def text(self):
        return f'{self.section}\n{self.rule}'


def load_rules(path, *, authority, version, scopes):
    """Read numbered requirements from an explicitly selected Markdown source."""
    path = Path(path)
    original = path.read_bytes()
    section = ''
    for line in original.decode('utf-8').splitlines():
        if line.startswith('#'):
            section = line.lstrip('# ').strip()
        match = re.match(r'^([A-Z][A-Z0-9]*-[0-9]+)\.\s+\S', line)
        if match:
            yield Rule(match[1], line, str(path), digest(original), section, authority, version,
                       tuple(scopes.get(match[1], ())))


class PolicyIndex:
    def __init__(self, rules, *, mode='lexical', encoder=None, threshold=DEVELOPMENT_THRESHOLD):
        if mode not in ('lexical', 'semantic', 'hybrid') or (mode != 'lexical' and encoder is None):
            raise ValueError('Explicitly configure a semantic encoder for semantic or hybrid policy retrieval.')
        self.mode, self.encoder, self.threshold = mode, encoder, threshold
        # Higher authority wins before newer version. Equal-authority differing texts require review.
        grouped = defaultdict(list)
        for rule in rules:
            grouped[rule.id].append(rule)
        self.rules, self.conflicts = [], {}
        for label, records in sorted(grouped.items()):
            rank = max((r.authority, r.version) for r in records)
            current = sorted((r for r in records if (r.authority, r.version) == rank), key=lambda r: r.source)
            if len({r.rule for r in current}) > 1:
                self.conflicts[label] = current
                self.rules.extend(current)
            else:
                self.rules.append(current[0])
        self.documents = [Counter(terms(r.text)) for r in self.rules]
        self.document_frequency = Counter(word for doc in self.documents for word in doc)
        self.average_length = sum(sum(d.values()) for d in self.documents) / max(1, len(self.documents))
        self.vectors = encoder.encode([r.text for r in self.rules]) if encoder is not None and self.rules else None

    def _lexical(self, words):
        count = len(self.rules)
        for doc in self.documents:
            size = sum(doc.values())
            weight = 1.2 * (0.25 + 0.75 * size / max(1, self.average_length))
            yield sum(math.log1p((count - self.document_frequency[t] + 0.5) /
                      (self.document_frequency[t] + 0.5)) * 2.2 * doc[t] / (doc[t] + weight)
                      for t in words if doc[t])

    def select(self, query, *, scopes=(), top_k=6):
        words = set(terms(query))
        lexical = list(self._lexical(words))
        semantic = self.vectors @ self.encoder.encode([query], query=True)[0] if self.vectors is not None else np.zeros(len(self.rules))
        lexical_rank = sorted(range(len(self.rules)), key=lambda i: (-lexical[i], i))
        semantic_rank = sorted(range(len(self.rules)), key=lambda i: (-semantic[i], i))
        lexical_fusion = {i: 1 / (20 + rank) for rank, i in enumerate(lexical_rank, 1) if lexical[i] > 0}
        semantic_fusion = {i: 1 / (20 + rank) for rank, i in enumerate(semantic_rank, 1) if semantic[i] >= self.threshold}
        matches = []
        scope = set(scopes)
        for i, rule in enumerate(self.rules):
            exact = bool(re.search(rf'(?<![\w-]){re.escape(rule.id)}(?![\w-])', query, re.I))
            metadata_match = bool(scope.intersection(rule.scopes))
            lexical_match = i in lexical_fusion and len(words.intersection(self.documents[i])) >= 2
            semantic_match = i in semantic_fusion
            relevant = {'lexical': lexical_match, 'semantic': semantic_match,
                        'hybrid': lexical_match or semantic_match}[self.mode]
            if not (exact or relevant):
                continue
            score = {'lexical': lexical_fusion.get(i, 0), 'semantic': semantic_fusion.get(i, 0),
                     'hybrid': lexical_fusion.get(i, 0) + semantic_fusion.get(i, 0)}[self.mode]
            matches.append((score, rule, exact or metadata_match))
        matches.sort(key=lambda row: (not row[2], -row[0], row[1].id, row[1].source))
        return {'evidence': [r for _, r, _ in matches[:top_k]],
                'applicable': [r for _, r, scoped in matches[:top_k] if scoped and r.id not in self.conflicts],
                'conflicts': sorted({r.id for _, r, scoped in matches if scoped and r.id in self.conflicts})}

    def retrieve_policy(self, query):
        return [{key: getattr(r, key) for key in ('id', 'rule', 'source', 'section', 'source_sha256')}
                for r in self.select(query)['evidence'] if r.id not in self.conflicts]
