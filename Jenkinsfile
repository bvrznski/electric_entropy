// Jenkinsfile for Electric Entropy - Product Catalog System
// This pipeline automates testing and building of the catalog system

pipeline {
    agent any
    
    environment {
        PYTHON_VERSION = '3.10'
        DB_PATH = 'data/catalog.db'
    }
    
    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }
        
        stage('Setup Python') {
            steps {
                sh 'python${PYTHON_VERSION} --version'
                sh 'pip install virtualenv'
            }
        }
        
        stage('Install Dependencies') {
            steps {
                sh 'pip install -r requirements.txt'
                sh 'pip install pytest'
            }
        }
        
        stage('Run Unit Tests') {
            steps {
                sh 'python -m pytest tests/ -v --tb=short'
            }
            post {
                success {
                    archiveArtifacts artifacts: 'tests/*.pyc', allowEmptyArchive: true
                }
            }
        }
        
        stage('Test CSV Normalization') {
            steps {
                sh 'python -m src.cli load-data --csv data/katalog_probka.csv --db data/test_catalog.db'
            }
        }
        
        stage('Test HTML Parsing and Merge') {
            steps {
                sh 'python -m src.cli load-data --csv data/katalog_probka.csv --html data/producent_novagen_snapshot.html'
            }
        }
        
        stage('Build Docker Image') {
            when {
                branch 'main'
            }
            steps {
                sh 'docker build -t electric-entropy:${BUILD_NUMBER} .'
            }
        }
    }
    
    post {
        always {
            cleanUp()
            junit 'tests/*.xml'  // if using pytest with junit output
        }
        success {
            echo 'Pipeline completed successfully!'
        }
        failure {
            echo 'Pipeline failed. Check logs for details.'
        }
    }
}