
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        SONAR_PROJECT_KEY = 'diya-chatbot'
        EC2_HOST = '3.80.84.73'
        EC2_DEPLOY_PATH = '/opt/chatbot'
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('SonarQube Analysis') {
            steps {
                withSonarQubeEnv('sonarqube') {
                    script {
                        def scannerHome = tool 'SonarScanner'

                        sh """
                            "${scannerHome}/bin/sonar-scanner" \
                            -Dsonar.projectKey=${SONAR_PROJECT_KEY} \
                            -Dsonar.projectName=Diya-Chatbot \
                            -Dsonar.sources=. \
                            '-Dsonar.exclusions=**/venv/**,**/.git/**,**/__pycache__/**,**/*.pyc,**/exports/**,**/logs/**,**/*.backup,**/.env*' \
                            -Dsonar.sourceEncoding=UTF-8
                        """
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Docker Build') {
            steps {
                sh '''
                    set -eu
                    docker build --pull -t diya-chatbot:ci .
                '''
            }
        }

        stage('Application Validation') {
            steps {
                sh '''
                    set -eu
                    docker run --rm \
                        --entrypoint python \
                        diya-chatbot:ci \
                        -m compileall -q .
                '''
            }
        }

        stage('Deploy Application to EC2') {
            steps {
                withCredentials([
                    sshUserPrivateKey(
                        credentialsId: 'chatbot-ec2-deploy-key',
                        keyFileVariable: 'SSH_KEY',
                        usernameVariable: 'SSH_USER'
                    )
                ]) {
                    sh '''
                        set -eu

                        ssh -i "$SSH_KEY" \
                            -o BatchMode=yes \
                            -o StrictHostKeyChecking=accept-new \
                            -o ConnectTimeout=15 \
                            "$SSH_USER@$EC2_HOST" \
                            "cd $EC2_DEPLOY_PATH && \
                            sudo -n git pull --ff-only origin main && \
                            sudo -n docker compose config --quiet && \
                            sudo -n docker compose build chatbot && \
                            sudo -n docker compose up -d --force-recreate chatbot"
                    '''
                }
            }
        }

        stage('Deployment Verification') {
            steps {
                withCredentials([
                    sshUserPrivateKey(
                        credentialsId: 'chatbot-ec2-deploy-key',
                        keyFileVariable: 'SSH_KEY',
                        usernameVariable: 'SSH_USER'
                    )
                ]) {
                    sh '''
                        set -eu

                        ssh -i "$SSH_KEY" \
                            -o BatchMode=yes \
                            -o StrictHostKeyChecking=accept-new \
                            "$SSH_USER@$EC2_HOST" \
                            "for i in \\$(seq 1 12); do \
                                if curl -fsS http://127.0.0.1/chatbot/api/health; then \
                                    exit 0; \
                                fi; \
                                sleep 5; \
                            done; \
                            sudo -n docker logs --tail=50 diya-chatbot; \
                            exit 1"
                    '''
                }
            }
        }
    }

    post {
        success {
            echo 'Diya Chatbot CI/CD Pipeline completed successfully!'
        }

        failure {
            echo 'Diya Chatbot CI/CD Pipeline failed. Check console output.'
        }
    }
}

