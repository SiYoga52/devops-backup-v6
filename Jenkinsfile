pipeline {
    agent any
    options {
        disableConcurrentBuilds()
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(numToKeepStr: '20'))
    }
    parameters {
        choice(name: 'ACTION', choices: ['demo', 'init', 'add', 'show', 'backup', 'list', 'verify', 'clear', 'restore'], description: 'Операция SQLite')
        string(name: 'VERSION_ID', defaultValue: '', description: 'Имя из list для verify и restore')
        string(name: 'KEEP', defaultValue: '5', description: 'Сколько копий хранить при backup')
        string(name: 'CLIENT_NAME', defaultValue: 'Анна', description: 'Учебное имя для add')
        booleanParam(name: 'CONFIRM_CHANGE', defaultValue: false, description: 'Подтверждаю clear или restore')
    }
    stages {
        stage('Checkout') {
            steps {
                deleteDir()
                checkout scm
                sh 'git log -1 --oneline'
            }
        }
        stage('Validate') {
            steps {
                script {
                    if (!(params.KEEP ==~ /[1-9][0-9]{0,2}/)) { error('KEEP: 1–999') }
                    if (params.ACTION in ['restore', 'verify']) {
                        if (!(params.VERSION_ID ==~ /backup_[0-9]{8}T[0-9]{6}_[0-9]{6}Z/)) {
                            error('Укажите VERSION_ID из list')
                        }
                    }
                    if ((params.ACTION in ['clear', 'restore']) && !params.CONFIRM_CHANGE) {
                        error('Нужно включить CONFIRM_CHANGE')
                    }
                    if (params.ACTION == 'add' && !params.CLIENT_NAME.trim()) { error('Введите CLIENT_NAME') }
                }
                sh 'docker info >/dev/null && ansible-playbook --version && bash -n job.sh && bash -n demo.sh'
            }
        }
        stage('Prepare storage') {
            steps {
                sh 'ansible-playbook -i localhost, ansible/prepare.yml'
            }
        }
        stage('Build') {
            steps {
                sh 'docker build -t sqlite-v6:local .'
            }
        }
        stage('Run') {
            steps {
                sh '''#!/usr/bin/env bash
set -euo pipefail
base="$HOME/.devops-backup-v6"
mounts=()
if [[ $ACTION != demo ]]; then
  mounts=(-v "$base/data:/state/data" -v "$base/backups:/state/backups")
fi
docker run --rm --network none --user "$(id -u):$(id -g)"  "${mounts[@]}" -e DEMO_DIR=/tmp -e ACTION -e CLIENT_NAME  -e VERSION_ID -e KEEP -e CONFIRM_CHANGE sqlite-v6:local 2>&1 | tee result.log
'''
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'result.log', allowEmptyArchive: true
        }
    }
}
