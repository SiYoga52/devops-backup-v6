// Only fixed command fragments reach sh. Values are quoted environment variables.
def db(String action, String value = '', boolean expectDamage = false) {
    def commands = [
        init: 'init', show: 'show', list: 'list', backup: 'backup',
        add: 'add -- "$VALUE"', verify: 'verify -- "$VALUE"',
        restore: 'restore -- "$VALUE"', clear: 'clear --confirm'
    ]
    if (!commands.containsKey(action)) {
        error("Неизвестная операция: ${action}")
    }
    def mounts = (env.V6_ACTION == 'demo' ?
        '-v "$WORKSPACE/demo:/state"'
        : '-v "$HOME/.devops-backup-v6/data:/state/data" -v "$HOME/.devops-backup-v6/backups:/state/backups"')
    def command = 'docker run --rm --network none --entrypoint python3 --user "$(id -u):$(id -g)" -e KEEP ' +
        mounts + ' sqlite-v6:groovy /app/db.py ' + commands[action] + ' > step.out 2> step.err'
    int status = 0
    withEnv(["VALUE=${value}", "KEEP=${env.V6_ACTION == 'demo' ? '3' : env.V6_KEEP}"]) {
        status = sh(label: action, script: command, returnStatus: true)
    }
    def output = readFile('step.out').trim()
    def diagnostic = readFile('step.err').trim()
    def result = (output + '\n' + diagnostic).trim()
    echo "${action}: ${result ?: 'OK'}"
    def previous = fileExists('result.log') ? readFile('result.log') : ''
    writeFile file: 'result.log', text: previous + (result ? result + '\n' : action + ': OK\n')
    if (expectDamage) {
        if (status != 1 || !diagnostic.contains('Не совпадают SHA-256')) {
            error('Ожидался отказ из-за контрольной суммы')
        }
    } else if (status != 0) {
        error("Операция ${action} завершилась с кодом ${status}")
    }
    return output
}

def runDemo() {
    // Only this workspace directory is mounted for the demo.
    sh 'mkdir -p demo'
    db('init')
    db('add', 'Анна')
    db('add', 'Борис')
    def before = db('show')
    def first = db('backup')
    db('verify', first)
    db('add', 'Вера')
    def second = db('backup')
    db('clear')
    if (db('show') != 'Строк: 0') { error('Таблица не очищена') }
    db('restore', first)
    if (db('show') != before) { error('Данные не восстановлены') }

    // Overwrite the checksum in the isolated second snapshot's manifest.
    if (!(second ==~ /backup_[0-9]{8}T[0-9]{6}_[0-9]{6}Z/)) { error('Неверная версия') }
    def path = "demo/backups/${second}/manifest.json"
    def original = readFile(path)
    writeFile file: path, text: original.replace('"file_sha256": "', '"file_sha256": "bad')
    db('restore', second, true)
    if (db('show') != before) { error('После отказа данные изменились') }
    db('restore', first)
    if (db('show') != before) { error('Ошибка повторного восстановления') }

    def expected = []
    for (int i = 0; i < 3; i++) { expected.add(db('backup')) }
    if (db('list') != expected.join('\n')) { error('Ошибка ротации') }
    for (int i = 0; i < expected.size(); i++) { db('verify', expected[i]) }
    echo 'Все проверки пройдены'
}

pipeline {
    agent any
    triggers {
        // Every day at 03:00 Samara time.
        cron('TZ=Europe/Samara\n0 3 * * *')
    }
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
                    def timer = currentBuild.getBuildCauses('hudson.triggers.TimerTrigger$TimerTriggerCause').size() > 0
                    env.V6_ACTION = timer ? 'backup' : (params.ACTION ?: 'demo')
                    env.V6_KEEP = timer ? '5' : params.KEEP
                    currentBuild.description = (timer ? 'По расписанию' : 'По запросу') + ' — ' + env.V6_ACTION
                    echo "Запуск: ${currentBuild.description}, KEEP=${env.V6_KEEP}"
                    if (!(env.V6_KEEP ==~ /[1-9][0-9]{0,2}/)) { error('KEEP: 1–999') }
                    if (env.V6_ACTION in ['restore', 'verify']) {
                        if (!(params.VERSION_ID ==~ /backup_[0-9]{8}T[0-9]{6}_[0-9]{6}Z/)) {
                            error('Укажите VERSION_ID из list')
                        }
                    }
                    if ((env.V6_ACTION in ['clear', 'restore']) && !params.CONFIRM_CHANGE) {
                        error('Нужно включить CONFIRM_CHANGE')
                    }
                    if (env.V6_ACTION == 'add' && !params.CLIENT_NAME.trim()) { error('Введите CLIENT_NAME') }
                }
                sh 'docker info >/dev/null && ansible-playbook --version'
            }
        }
        stage('Prepare storage') {
            steps {
                sh 'ansible-playbook -i localhost, ansible/prepare.yml'
            }
        }
        stage('Build') {
            steps {
                sh 'docker build -t sqlite-v6:groovy .'
            }
        }
        stage('Test') {
            when { expression { env.V6_ACTION == 'demo' } }
            steps {
                script {
                    if (fileExists('test_db.py')) {
                        sh 'python3 -m unittest -v test_db'
                    }
                    runDemo()
                }
            }
        }
        stage('Run') {
            when { expression { env.V6_ACTION != 'demo' } }
            steps {
                script {
                    def value = env.V6_ACTION == 'add' ? params.CLIENT_NAME : params.VERSION_ID
                    def output = db(env.V6_ACTION, value ?: '')
                    if (env.V6_ACTION == 'backup') {
                        db('verify', output)
                    }
                }
            }
        }
    }
    post {
        always {
            archiveArtifacts artifacts: 'result.log', allowEmptyArchive: true
        }
    }
}
