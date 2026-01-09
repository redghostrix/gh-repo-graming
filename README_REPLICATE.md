# Git Repository Commit Replicator

A Python script that replicates commits from a source repository to a target repository with modified author information while preserving original timestamps and code changes.

## Features

- Copies all commits from source to target repository
- Preserves original commit timestamps and messages
- Changes author name and email to new values
- Supports both remote and local repositories
- Handles empty target repositories
- Interactive and command-line modes
- Dry-run option for testing
- Custom branch support
- Progress tracking and error handling

## Requirements

- Python 3.6+
- Git installed and accessible from command line
- Access to both source and target repositories

## Usage

### Interactive Mode

Simply run the script without arguments:

```bash
python replicate_commits.py
```

You'll be prompted to enter:
- Source repository URL or path
- Target repository URL or path
- New author name
- New author email
- Target branch (optional, defaults to main)

### Command-Line Mode

Provide all parameters as arguments:

```bash
python replicate_commits.py \
  https://github.com/user/source-repo.git \
  https://github.com/user/target-repo.git \
  "John Doe" \
  "john@example.com"
```

### Advanced Options

#### Custom Branch

```bash
python replicate_commits.py \
  source_repo target_repo "Name" "email@example.com" \
  --branch master
```

#### Dry Run (Test Without Pushing)

```bash
python replicate_commits.py \
  source_repo target_repo "Name" "email@example.com" \
  --dry-run
```

### Help

```bash
python replicate_commits.py --help
```

## How It Works

1. **Clone Repositories**: Creates temporary directory and clones both source and target repos
2. **Read Commits**: Extracts all commits from source repo in chronological order
3. **Replicate**: For each commit:
   - Gets the full diff and commit message
   - Applies changes to target repository
   - Creates new commit with:
     - Same code changes
     - Same commit message
     - Same timestamp
     - New author information
4. **Push**: Pushes all commits to target repository
5. **Cleanup**: Removes temporary files

## Important Notes

- The script will **force push** to the target repository, overwriting its history
- Make sure you have write access to the target repository
- For GitHub repositories, you may need to:
  - Use SSH URLs with configured SSH keys, or
  - Use HTTPS URLs with personal access tokens
- The target repository can be empty or existing
- Original commit hashes will change due to new author information

## Example Scenarios

### Migrating a Repository to a New Account

```bash
python replicate_commits.py \
  https://github.com/olduser/myproject.git \
  https://github.com/newuser/myproject.git \
  "New User" \
  "newuser@email.com"
```

### Testing Locally First

```bash
# Create a test target repo
mkdir /tmp/test-target
cd /tmp/test-target
git init --bare

# Run dry-run
python replicate_commits.py \
  https://github.com/user/source.git \
  /tmp/test-target \
  "Test User" \
  "test@example.com" \
  --dry-run
```

### Using Local Repositories

```bash
python replicate_commits.py \
  /path/to/source/repo \
  /path/to/target/repo \
  "Author Name" \
  "author@email.com"
```

## Troubleshooting

### Authentication Issues

If you encounter authentication issues:
- For HTTPS: Use personal access tokens
- For SSH: Ensure SSH keys are configured

### Empty Repository Error

If the target repository is empty and gives errors, the script will automatically initialize it.

### Commit Apply Failures

If some commits fail to apply cleanly, the script will:
- Log the error
- Continue with remaining commits
- Report success count at the end

## Security Considerations

- Never commit sensitive information (passwords, tokens, keys)
- Review the source repository before replication
- Ensure you have authorization to replicate the repository
- The target repository history will be completely replaced

## License

Use at your own risk. Ensure you have proper authorization before replicating repositories.
