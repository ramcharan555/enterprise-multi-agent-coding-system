from collections import Counter
from dataclasses import asdict, dataclass


@dataclass
class FileInfo:
    path: str
    language: str
    size_bytes: int
    line_count: int


@dataclass
class GitInfo:
    is_git_repository: bool
    branch: str | None = None
    commit: str | None = None
    remote_url: str | None = None


@dataclass
class RepositoryInfo:
    name: str
    path: str
    git: GitInfo
    files: list[FileInfo]

    def to_dict(self):
        return {
            "name": self.name,
            "path": self.path,
            "git": asdict(self.git),
            "statistics": {
                "total_files": len(self.files),
                "total_bytes": sum(file.size_bytes for file in self.files),
                "total_lines": sum(file.line_count for file in self.files),
                "languages": dict(Counter(file.language for file in self.files)),
            },
            "files": [asdict(file) for file in self.files],
        }
