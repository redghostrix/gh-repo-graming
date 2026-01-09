#!/usr/bin/env python3
"""
Script to replicate commits from a source repository to a target repository
with modified author information while preserving original timestamps and changes.
"""

import subprocess
import sys
import os
import tempfile
import shutil
from pathlib import Path


class RepoReplicator:
    def __init__(self, source_repo, target_repo, new_author_name, new_author_email, branch="main", dry_run=False):
        self.source_repo = source_repo
        self.target_repo = target_repo
        self.new_author_name = new_author_name
        self.new_author_email = new_author_email
        self.branch = branch
        self.dry_run = dry_run
        self.temp_dir = None

    def run_command(self, cmd, cwd=None, env=None, suppress_errors=False):
        """Execute a shell command and return output."""
        try:
            # Suppress detached HEAD warnings
            if env is None:
                env = os.environ.copy()
            env["GIT_TERMINAL_PROMPT"] = "0"

            result = subprocess.run(
                cmd,
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                check=True
            )
            return result.stdout.strip()
        except subprocess.CalledProcessError as e:
            if not suppress_errors:
                print(f"Error executing command: {' '.join(cmd)}")
                print(f"Error: {e.stderr}")
            raise

    def clone_repository(self):
        """Clone source repository to temporary directory."""
        self.temp_dir = tempfile.mkdtemp(prefix="repo_replicator_")
        print(f"Created temporary directory: {self.temp_dir}")

        self.repo_path = Path(self.temp_dir) / "repo"

        print(f"Cloning source repository: {self.source_repo}")
        self.run_command(["git", "clone", self.source_repo, str(self.repo_path)])

        # Add target remote
        print(f"Adding target remote: {self.target_repo}")
        self.run_command(["git", "remote", "add", "target", self.target_repo], cwd=str(self.repo_path))

    def get_all_commits(self):
        """Get all commits from source repository in chronological order."""
        print("Fetching commit history from source repository...")

        # Get commits in reverse order (oldest first)
        commit_format = "%H|%an|%ae|%at|%cn|%ce|%ct|%s"
        output = self.run_command(
            ["git", "log", "--reverse", f"--format={commit_format}"],
            cwd=str(self.repo_path)
        )

        commits = []
        for line in output.split("\n"):
            if not line:
                continue
            parts = line.split("|", 7)
            commits.append({
                "hash": parts[0],
                "author_name": parts[1],
                "author_email": parts[2],
                "author_date": parts[3],
                "committer_name": parts[4],
                "committer_email": parts[5],
                "committer_date": parts[6],
                "subject": parts[7] if len(parts) > 7 else ""
            })

        print(f"Found {len(commits)} commits to replicate")
        return commits

    def get_commit_message(self, commit_hash):
        """Get full commit message for a specific commit."""
        return self.run_command(
            ["git", "log", "-1", "--format=%B", commit_hash],
            cwd=str(self.repo_path)
        )

    def replicate_commit(self, commit_info, is_first_commit):
        """Replicate a single commit to target repository."""
        commit_hash = commit_info["hash"]
        print(f"Replicating commit {commit_hash[:8]}: {commit_info['subject']}")

        # Get the full commit message
        commit_message = self.get_commit_message(commit_hash)

        # If this is the first commit, create a new orphan branch
        if is_first_commit:
            # Create new orphan branch for replication
            self.run_command(["git", "checkout", "--orphan", "replicated"], cwd=str(self.repo_path))

            # Remove any files that might be staged
            try:
                self.run_command(["git", "rm", "-rf", "."], cwd=str(self.repo_path), suppress_errors=True)
            except subprocess.CalledProcessError:
                pass

            # Checkout files from the first commit
            self.run_command(["git", "checkout", commit_hash, "--", "."], cwd=str(self.repo_path))

            # Add all files
            self.run_command(["git", "add", "-A"], cwd=str(self.repo_path))
        else:
            # Switch to replicated branch
            self.run_command(["git", "checkout", "replicated"], cwd=str(self.repo_path))

            # Remove all tracked files
            try:
                self.run_command(["git", "rm", "-rf", "."], cwd=str(self.repo_path), suppress_errors=True)
            except subprocess.CalledProcessError:
                pass

            # Checkout files from the target commit
            self.run_command(["git", "checkout", commit_hash, "--", "."], cwd=str(self.repo_path))

            # Stage all changes (including deletions and new files)
            self.run_command(["git", "add", "-A"], cwd=str(self.repo_path))

        # Check if there are changes to commit
        try:
            status = self.run_command(["git", "status", "--porcelain"], cwd=str(self.repo_path))
            if not status and not is_first_commit:
                print(f"  Skipping {commit_hash[:8]} - no changes to commit")
                return
        except:
            pass

        # Prepare environment variables for commit with new author info
        env = os.environ.copy()
        env["GIT_AUTHOR_NAME"] = self.new_author_name
        env["GIT_AUTHOR_EMAIL"] = self.new_author_email
        env["GIT_COMMITTER_NAME"] = self.new_author_name
        env["GIT_COMMITTER_EMAIL"] = self.new_author_email
        env["GIT_AUTHOR_DATE"] = commit_info["author_date"]
        env["GIT_COMMITTER_DATE"] = commit_info["committer_date"]

        # Create commit with preserved timestamp and new author
        self.run_command(
            ["git", "commit", "-m", commit_message],
            cwd=str(self.repo_path),
            env=env
        )
        print(f"  Committed successfully")

    def push_to_target(self):
        """Push all commits to target repository."""
        if self.dry_run:
            print("DRY RUN: Skipping push to target repository")
            print("To actually push, run without --dry-run flag")
            return

        print("Pushing commits to target repository...")
        try:
            # Push the replicated branch to target remote
            self.run_command(
                ["git", "push", "target", f"replicated:{self.branch}", "--force"],
                cwd=str(self.repo_path)
            )
            print("Push completed successfully!")
        except subprocess.CalledProcessError as e:
            print("Warning: Push failed. You may need to push manually.")
            print(f"Repository location: {self.repo_path}")
            raise

    def cleanup(self):
        """Clean up temporary directory."""
        if self.temp_dir and Path(self.temp_dir).exists():
            print(f"Cleaning up temporary directory: {self.temp_dir}")
            shutil.rmtree(self.temp_dir)

    def replicate(self):
        """Main method to replicate all commits."""
        try:
            self.clone_repository()
            commits = self.get_all_commits()

            if not commits:
                print("No commits found in source repository")
                return

            print()
            print(f"Starting replication of {len(commits)} commits...")
            print()

            # Replicate each commit
            success_count = 0
            for idx, commit_info in enumerate(commits):
                is_first = (idx == 0)
                try:
                    print(f"[{idx + 1}/{len(commits)}] ", end="")
                    self.replicate_commit(commit_info, is_first)
                    success_count += 1
                except Exception as e:
                    print(f"  Error replicating commit: {e}")
                    print("  Continuing with next commit...")

            print()
            print(f"Successfully replicated {success_count} out of {len(commits)} commits")
            print()

            if success_count > 0:
                self.push_to_target()
            else:
                print("No commits were replicated successfully. Skipping push.")

        except Exception as e:
            print(f"Fatal error during replication: {e}")
            raise
        finally:
            if not self.dry_run:
                self.cleanup()
            else:
                print(f"DRY RUN: Temporary directory preserved at: {self.temp_dir}")


def main():
    """Main entry point for the script."""
    print("=" * 60)
    print("Git Repository Commit Replicator")
    print("=" * 60)
    print()

    # Parse command-line arguments
    import argparse
    parser = argparse.ArgumentParser(
        description="Replicate commits from source to target repository with new author info",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive mode
  python replicate_commits.py

  # Command-line mode
  python replicate_commits.py \\
    https://github.com/user/source-repo.git \\
    https://github.com/user/target-repo.git \\
    "John Doe" \\
    "john@example.com"

  # With custom branch
  python replicate_commits.py \\
    https://github.com/user/source-repo.git \\
    https://github.com/user/target-repo.git \\
    "John Doe" \\
    "john@example.com" \\
    --branch master

  # Dry run (no push)
  python replicate_commits.py \\
    source_repo target_repo "Name" "email@example.com" --dry-run
        """
    )
    parser.add_argument("source_repo", nargs="?", help="Source repository URL or path")
    parser.add_argument("target_repo", nargs="?", help="Target repository URL or path")
    parser.add_argument("author_name", nargs="?", help="New author name")
    parser.add_argument("author_email", nargs="?", help="New author email")
    parser.add_argument("--branch", "-b", default="main", help="Branch to push to (default: main)")
    parser.add_argument("--dry-run", "-d", action="store_true", help="Run without pushing (for testing)")

    args = parser.parse_args()

    # Get configuration from user if not provided via command line
    if args.source_repo and args.target_repo and args.author_name and args.author_email:
        source_repo = args.source_repo
        target_repo = args.target_repo
        new_author_name = args.author_name
        new_author_email = args.author_email
    else:
        print("Interactive Mode")
        print("-" * 60)
        source_repo = input("Source repository URL or path: ").strip()
        target_repo = input("Target repository URL or path: ").strip()
        new_author_name = input("New author name: ").strip()
        new_author_email = input("New author email: ").strip()

        if not args.branch or args.branch == "main":
            branch_input = input("Target branch (default: main): ").strip()
            if branch_input:
                args.branch = branch_input

    # Validate inputs
    if not all([source_repo, target_repo, new_author_name, new_author_email]):
        print("Error: All fields are required")
        sys.exit(1)

    print()
    print("Configuration:")
    print("-" * 60)
    print(f"Source Repository: {source_repo}")
    print(f"Target Repository: {target_repo}")
    print(f"New Author: {new_author_name} <{new_author_email}>")
    print(f"Target Branch: {args.branch}")
    print(f"Dry Run: {'Yes' if args.dry_run else 'No'}")
    print()

    if not args.dry_run:
        confirm = input("Proceed with replication? (yes/no): ").strip().lower()
        if confirm not in ['yes', 'y']:
            print("Aborted by user")
            return

    print()
    replicator = RepoReplicator(
        source_repo,
        target_repo,
        new_author_name,
        new_author_email,
        branch=args.branch,
        dry_run=args.dry_run
    )
    replicator.replicate()

    print()
    print("=" * 60)
    if args.dry_run:
        print("Dry run completed successfully!")
    else:
        print("Replication completed successfully!")
    print("=" * 60)


if __name__ == "__main__":
    main()
