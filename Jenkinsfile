pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build') {
            steps {
                echo 'ShopSphere source code downloaded successfully!'
                sh 'ls -la'
            }
        }

        stage('Success') {
            steps {
                echo 'ShopSphere CI pipeline completed!'
            }
        }
    }
}
