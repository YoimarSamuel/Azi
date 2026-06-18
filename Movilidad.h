#include <Servo.h>

// ================== SERVOS ==================
Servo servoSensor;  // Servo que mueve el sensor ultrasónico
Servo servo1;   
Servo servo2;   
Servo servo3;   
Servo servo4;   

// Pines de los servos
int pinServoSensor = 4;  // Cambiado para evitar conflicto
int pinServo1 = 9;  
int pinServo2 = 10; 
int pinServo3 = 11; 
int pinServo4 = 12; 

// Variables para el servo del sensor
int servoReadLeft = 0;
int servoReadRight = 0;

// ================== MOTORES DC ==================
// Pines de velocidad (PWM)
int VelocidadMotor1 = 5; 
int VelocidadMotor2 = 6;

// Pines de control de dirección
int Motor1A = 13; 
int Motor1B = 12;  
int Motor2C = 8; 
int Motor2D = 10; 

// ================== SENSOR ULTRASÓNICO ==================
int echoPin = 2; 
int trigPin = 3; 
long duration; 
int distance; 

// ================== SETUP ==================
void setup() {
  delay(1000);

  // Vinculamos servos
  servoSensor.attach(pinServoSensor);
  servo1.attach(pinServo1);
  servo2.attach(pinServo2);
  servo3.attach(pinServo3);
  servo4.attach(pinServo4);

  // Colocamos servos iniciales
  servoSensor.write(90); // Mirando al frente
  servo1.write(0);
  servo2.write(0);
  servo3.write(0);
  servo4.write(0);

  // Pines del sensor ultrasónico
  pinMode(trigPin, OUTPUT); 
  pinMode(echoPin, INPUT); 

  // Pines de motores
  pinMode(Motor1A,OUTPUT);
  pinMode(Motor1B,OUTPUT);
  pinMode(Motor2C,OUTPUT);
  pinMode(Motor2D,OUTPUT);
  pinMode(VelocidadMotor1, OUTPUT);
  pinMode(VelocidadMotor2, OUTPUT);

  // Velocidad inicial de motores
  analogWrite(VelocidadMotor1, 75); 
  analogWrite(VelocidadMotor2, 80);  

  Serial.begin(9600);
}

// ================== LOOP ==================
void loop() {
  delay(50); 

  distance = medirDistancia();
  Serial.println(distance);

  if(distance < 15){
    stopCar();
    
    // Miramos a la derecha    
    servoSensor.write(10);  
    delay(600); 
    servoReadRight = medirDistancia();

    // Miramos a la izquierda                             
    servoSensor.write(170);  
    delay(600); 
    servoReadLeft = medirDistancia();

    // Miramos de frente 
    servoSensor.write(90);  
    delay(600); 

    if(servoReadLeft > servoReadRight){
      Serial.println("Giro izquierda");
      turnLeftCar();
    }

    if(servoReadRight >= servoReadLeft){
      Serial.println("Giro derecha");
      turnRightCar(); 
    }

    // Cada vez que evite un obstáculo, movemos los 4 servos
    moverServosExtra();
  }
  
  if(distance > 15){
    Serial.println("Recto");
    moveForwardCar();
  }
}

// ================== FUNCIONES ==================
void stopCar(){
  digitalWrite(Motor1A, LOW);
  digitalWrite(Motor2D, LOW);                       
  digitalWrite(Motor1B, LOW);
  digitalWrite(Motor2C, LOW); 
}

void turnRightCar(){
  digitalWrite(Motor1A, HIGH);
  digitalWrite(Motor1B, LOW);
  digitalWrite(Motor2C, LOW);
  digitalWrite(Motor2D, HIGH);
  delay(250);
}

void turnLeftCar(){
  digitalWrite(Motor1A, LOW);
  digitalWrite(Motor1B, HIGH);
  digitalWrite(Motor2C, HIGH);
  digitalWrite(Motor2D, LOW);
  delay(250);
}

void moveForwardCar(){
  digitalWrite(Motor1A, HIGH);
  digitalWrite(Motor1B, LOW);
  digitalWrite(Motor2C, LOW);
  digitalWrite(Motor2D, HIGH); 
}

int medirDistancia(){
  digitalWrite(trigPin, LOW);
  delayMicroseconds(2);
  digitalWrite(trigPin, HIGH);
  delayMicroseconds(10);
  digitalWrite(trigPin, LOW);
  
  duration = pulseIn(echoPin, HIGH);
  distance = duration * 0.034 / 2;
  return distance;    
}

// ================== FUNCIÓN PARA LOS 4 SERVOS ==================
void moverServosExtra() {
  // 1. Mover servos 1 y 2 a 90°
  for (int angulo = 0; angulo <= 90; angulo++) {
    servo1.write(angulo);
    servo2.write(angulo);
    delay(15);
  }

  // 2. Mover servos 3 y 4 a 90°
  for (int angulo = 0; angulo <= 90; angulo++) {
    servo3.write(angulo);
    servo4.write(angulo);
    delay(15);
  }

  // 3. Esperar 3 segundos
  delay(3000);

  // 4. Regresar todos a 0°
  for (int angulo = 90; angulo >= 0; angulo--) {
    servo3.write(angulo);
    servo4.write(angulo);
    delay(15);
  }

  for (int angulo = 90; angulo >= 0; angulo--) {
    servo1.write(angulo);
    servo2.write(angulo);
    delay(15);
  }
}
