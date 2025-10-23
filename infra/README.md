# GitHub Repository-as-Code

This project implements a "Repository-as-Code" system that allows you to define GitHub repositories using YAML configuration files and automatically create them using the GitHub API.

## 📁 Project Structure

```
infra/
├── repos/              # YAML repository definitions
│    ├── frontend.yaml  # Frontend repository configuration
│    └── backend.yaml   # Backend repository configuration
├── scripts/
│    └── create_repo.py # Repository creation script
├── requirements.txt    # Python dependencies
└── README.md          # This file
```

## 🔧 Setup

1. Install the required Python packages:
   ```bash
   pip install -r requirements.txt
   ```

2. Set up your GitHub personal access token:
   - Create a token at: https://github.com/settings/tokens
   - Required scopes: `repo`, `workflow`
   - Export the token as an environment variable:
     ```bash
     # Windows CMD
     set GITHUB_TOKEN=your_token_here
     
     # PowerShell
     $env:GITHUB_TOKEN="your_token_here"
     ```

## 📝 Repository Configuration

Create YAML files in the `repos/` directory to define your repositories. Example structure:

```yaml
repository:
  name: my-repo
  description: "Repository description"
  private: false
  topics: ["topic1", "topic2"]
  license_template: mit
  gitignore_template: Node
  auto_init: true

ci_cd:
  provider: github-actions
  environments:
    - dev
    - prod
  workflow: nodejs

aws:
  deploy_target: s3
  region: ap-southeast-1
```

### Available Configuration Options

#### Repository Settings
- `name`: Repository name (required)
- `description`: Repository description
- `private`: Boolean to set repository visibility
- `topics`: List of repository topics
- `license_template`: Template for LICENSE file
- `gitignore_template`: Template for .gitignore
- `auto_init`: Initialize with README.md

#### CI/CD Configuration
- `provider`: CI/CD provider (currently supports github-actions)
- `environments`: List of deployment environments
- `workflow`: Type of workflow template

#### AWS Configuration
- `deploy_target`: AWS deployment target (e.g., s3, ecs)
- `region`: AWS region for deployment

## 🚀 Usage

Run the create_repo.py script to create repositories defined in your YAML files:

```bash
python scripts/create_repo.py
```

The script will:
1. Load all YAML files from the repos/ directory
2. Create repositories using the GitHub API
3. Configure repository settings (topics, visibility, etc.)
4. Display success/failure status for each repository

## 🔍 Error Handling

The script provides detailed error messages when:
- YAML files fail to load
- GitHub API calls fail
- Required configuration is missing
- Authentication fails

## 🔒 Security Notes

- Never commit your GitHub token to version control
- Use environment variables for sensitive information
- Review repository visibility settings before creation
- Consider using GitHub's SAML SSO if available

## 📚 License

MIT License - Feel free to use and modify as needed.
