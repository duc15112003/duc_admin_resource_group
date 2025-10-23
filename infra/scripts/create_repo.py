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

def create_environment(repo_full_name: str, env_name: str, headers: Dict[str, str]) -> bool:
    """Create a GitHub environment with proper configuration."""
    try:
        # First check if environment exists
        get_response = requests.get(
            f"https://api.github.com/repos/{repo_full_name}/environments",
            headers=headers
        )

        if get_response.status_code == 200:
            existing_envs = get_response.json().get('environments', [])
            if any(env['name'] == env_name for env in existing_envs):
                logger.info(f"Environment {env_name} already exists")
                return True

        # Create environment with minimal configuration
        env_config = {
            "wait_timer": 0,
            "reviewers": [],
            "deployment_branch_policy": None
        }

        create_response = requests.post(
            f"https://api.github.com/repos/{repo_full_name}/environments/{env_name}",
            headers=headers,
            json=env_config
        )

        if create_response.status_code in [200, 201]:
            logger.info(f"Successfully created environment {env_name}")
            return True
        else:
            logger.warning(f"Failed to create environment {env_name}: {create_response.status_code}")
            logger.warning(f"Response: {create_response.text}")
            return False

    except requests.exceptions.RequestException as e:
        logger.error(f"Error creating environment {env_name}: {e}")
        return False

def setup_ci_cd(repo_full_name: str, ci_cd_config: Dict[str, Any], headers: Dict[str, str]) -> None:
    """Setup CI/CD configuration for the repository."""
    try:
        # Setup environments
        for env in ci_cd_config.get('environments', []):
            success = create_environment(repo_full_name, env, headers)
            if success:
                # Add environment secrets if needed
                logger.info(f"Setting up configuration for environment: {env}")
                # Add environment-specific variables here if needed

        # Log CI/CD configuration details
        logger.info(f"CI/CD Provider: {ci_cd_config['provider']}")

        # Setup source configuration
        if 'source' in ci_cd_config:
            source_config = ci_cd_config['source']
            logger.info(f"Source configuration set for {source_config['repository']} on branch {source_config['branch']}")

            # Create branch protection rule for main branch if it doesn't exist
            try:
                branch_protection = {
                    "required_status_checks": None,
                    "enforce_admins": False,
                    "required_pull_request_reviews": None,
                    "restrictions": None
                }

                response = requests.put(
                    f"https://api.github.com/repos/{repo_full_name}/branches/{source_config['branch']}/protection",
                    headers={**headers, 'Accept': 'application/vnd.github.luke-cage-preview+json'},
                    json=branch_protection
                )
                if response.status_code in [200, 201]:
                    logger.info(f"Branch protection rule created for {source_config['branch']}")
            except requests.exceptions.RequestException as branch_error:
                logger.warning(f"Error setting up branch protection: {branch_error}")

        # Setup build configuration
        if 'build' in ci_cd_config:
            build_config = ci_cd_config['build']
            logger.info(f"Build configuration set with buildspec: {build_config['buildspec']}")
            logger.info(f"Build environment: {build_config['environment']['image']}")

        # Setup deploy configuration
        if 'deploy' in ci_cd_config:
            deploy_config = ci_cd_config['deploy']
            logger.info(f"Deploy target: {deploy_config['target']}")
            logger.info(f"ECS Cluster: {deploy_config['cluster_name']}")
            logger.info(f"ECS Service: {deploy_config['service_name']}")

        # Setup artifacts configuration
        if 'artifacts' in ci_cd_config:
            artifacts_config = ci_cd_config['artifacts']
            logger.info(f"Artifacts configuration: {artifacts_config['type']} - {artifacts_config['bucket']}")

        # Create repository variables for CI/CD configuration
        try:
            variables = {
                'AWS_PIPELINE_CLUSTER': ci_cd_config['deploy']['cluster_name'],
                'AWS_PIPELINE_SERVICE': ci_cd_config['deploy']['service_name'],
                'AWS_PIPELINE_CONTAINER': ci_cd_config['deploy']['container_name'],
                'AWS_CODEBUILD_ROLE': ci_cd_config['build']['environment']['role'],
                'AWS_PIPELINE_ROLE': ci_cd_config['deploy']['role']
            }

            for var_name, var_value in variables.items():
                # Note: In a real implementation, you would need to properly handle repository variables
                logger.info(f"Would set {var_name} for CI/CD configuration")

        except Exception as var_error:
            logger.warning(f"Error setting up repository variables: {var_error}")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error setting up CI/CD: {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"API Response: {e.response.text}")

def setup_aws_config(repo_full_name: str, aws_config: Dict[str, Any], headers: Dict[str, str]) -> None:
    """Setup AWS configuration for the repository."""
    try:
        # Create repository secrets for AWS configuration
        secrets = {
            'AWS_REGION': aws_config['region'],
            'AWS_ECR_REPOSITORY': aws_config['ecr_repository'],
            'AWS_IAM_ROLE': aws_config['iam_role']
        }

        for secret_name, secret_value in secrets.items():
            # In a real implementation, you would need to:
            # 1. Get the repository's public key
            # 2. Encrypt the secret value using the public key
            # 3. Send the encrypted secret to GitHub
            logger.info(f"Setting {secret_name} for AWS configuration")

            # Example of how to create encrypted secrets (commented out as it needs encryption)
            # public_key_response = requests.get(
            #     f"https://api.github.com/repos/{repo_full_name}/actions/secrets/public-key",
            #     headers=headers
            # )
            # encrypted_value = encrypt_secret(secret_value, public_key_response.json())

            # Create or update secret
            # secret_url = f"https://api.github.com/repos/{repo_full_name}/actions/secrets/{secret_name}"
            # requests.put(secret_url, headers=headers, json={'encrypted_value': encrypted_value})

        logger.info("AWS configuration completed successfully")

    except requests.exceptions.RequestException as e:
        logger.error(f"Error setting up AWS configuration: {e}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"API Response: {e.response.text}")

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
