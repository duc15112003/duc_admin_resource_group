#!/usr/bin/env python3
import os
import sys
import yaml
import boto3
import requests
from pathlib import Path
from typing import Dict, Any
import logging
from botocore.exceptions import ClientError

# Cấu hình logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def get_github_token_from_ssm(parameter_name: str = '/github/token', region: str = 'ap-southeast-1') -> str:
    """
    Get GitHub token from AWS Systems Manager Parameter Store
    """
    try:
        ssm = boto3.client('ssm', region_name=region)
        response = ssm.get_parameter(
            Name=parameter_name,
            WithDecryption=True
        )
        return response['Parameter']['Value']
    except ClientError as e:
        logger.error(f"Error getting GitHub token from SSM: {e}")
        raise ValueError("Could not retrieve GitHub token from AWS SSM")

def load_yaml_file(file_path: str) -> Dict[str, Any]:
    """Load and parse a YAML file."""
    try:
        with open(file_path, 'r') as f:
            return yaml.safe_load(f)
    except Exception as e:
        logger.error(f"Error loading YAML file {file_path}: {e}")
        return None

def create_github_repository(config: Dict[str, Any], github_token: str) -> bool:
    """Create a GitHub repository using the provided configuration."""
    headers = {
        'Authorization': f'token {github_token}',
        'Accept': 'application/vnd.github.v3+json'
    }

    # Extract repository configuration
    repo_config = config['repository']

    # Prepare the payload for GitHub API
    payload = {
        'name': repo_config['name'],
        'description': repo_config['description'],
        'private': repo_config['private'],
        'auto_init': repo_config.get('auto_init', True),
        'gitignore_template': repo_config.get('gitignore_template'),
        'license_template': repo_config.get('license_template'),
    }

    try:
        # Create the repository
        response = requests.post(
            'https://api.github.com/user/repos',
            headers=headers,
            json=payload
        )
        response.raise_for_status()

        repo_data = response.json()
        logger.info(f"Successfully created repository: {repo_data['html_url']}")

        # Add topics if specified
        if 'topics' in repo_config:
            topics_response = requests.put(
                f"https://api.github.com/repos/{repo_data['full_name']}/topics",
                headers={**headers, 'Accept': 'application/vnd.github.mercy-preview+json'},
                json={'names': repo_config['topics']}
            )
            topics_response.raise_for_status()
            logger.info(f"Successfully added topics to {repo_config['name']}")

        # Handle CI/CD configuration if specified
        if 'ci_cd' in config:
            setup_ci_cd(repo_data['full_name'], config['ci_cd'], headers)

        # Handle AWS configuration if specified
        if 'aws' in config:
            setup_aws_config(repo_data['full_name'], config['aws'], headers)

        return True

    except requests.exceptions.RequestException as e:
        logger.error(f"Error creating repository {repo_config['name']}: {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"API Response: {e.response.text}")
        return False

def setup_ci_cd(repo_full_name: str, ci_cd_config: Dict[str, Any], headers: Dict[str, str]) -> None:
    """Setup CI/CD configuration for the repository."""
    try:
        # Setup environments
        for env in ci_cd_config.get('environments', []):
            response = requests.post(
                f"https://api.github.com/repos/{repo_full_name}/environments/{env}",
                headers=headers
            )
            response.raise_for_status()
            logger.info(f"Created environment: {env}")

        # Setup workflow if specified
        if 'workflow' in ci_cd_config:
            # Implementation for workflow setup would go here
            logger.info(f"Workflow type {ci_cd_config['workflow']} noted for setup")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error setting up CI/CD: {e}")

def setup_aws_config(repo_full_name: str, aws_config: Dict[str, Any], headers: Dict[str, str]) -> None:
    """Setup AWS configuration for the repository."""
    try:
        # Create repository secrets for AWS configuration
        secrets = {
            'AWS_REGION': aws_config['region'],
            'AWS_DEPLOY_TARGET': aws_config['deploy_target']
        }

        for secret_name, secret_value in secrets.items():
            # Note: In a real implementation, you would need to properly encrypt these
            # using GitHub's public key before sending
            logger.info(f"Would set {secret_name} for AWS configuration")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error setting up AWS configuration: {e}")

def main():
    try:
        # Get GitHub token from AWS SSM instead of environment variable
        github_token = get_github_token_from_ssm()
    except ValueError as e:
        logger.error(str(e))
        sys.exit(1)

    # Get the repos directory path
    script_dir = Path(__file__).parent
    repos_dir = script_dir.parent / 'repos'

    if not repos_dir.exists():
        logger.error(f"Repos directory not found: {repos_dir}")
        sys.exit(1)

    # Process all YAML files in the repos directory
    success_count = 0
    failure_count = 0

    for yaml_file in repos_dir.glob('*.yaml'):
        logger.info(f"\nProcessing {yaml_file.name}...")
        config = load_yaml_file(str(yaml_file))

        if config:
            if create_github_repository(config, github_token):
                success_count += 1
            else:
                failure_count += 1

    logger.info(f"\nSummary:")
    logger.info(f"Successfully created: {success_count} repositories")
    logger.info(f"Failed to create: {failure_count} repositories")

if __name__ == '__main__':
    main()
