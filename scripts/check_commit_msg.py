import re
import sys

PATTERN = re.compile(
    r"^(feat|fix|docs|style|refactor|test|chore|ci|perf|build|revert)"
    r"(\(.+\))?"
    r"!?"
    r": .+"
)


def main():
    if len(sys.argv) < 2:
        print("Usage: python check_commit_msg.py <commit-msg-file>")
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        message = f.readline().strip()

    if not PATTERN.match(message):
        print(f"Bad commit message: {message}")
        print()
        print("Expected format: <type>(<scope>): <description>")
        print("  type: feat | fix | docs | style | refactor | test | chore | ci | perf | build | revert")
        print("  scope: optional, e.g. (api), (cli), (ci)")
        print()
        print("Examples:")
        print("  feat(api): add user endpoint")
        print("  fix: resolve null pointer in parser")
        print("  chore(ci): update pipeline config")
        sys.exit(1)


if __name__ == "__main__":
    main()
