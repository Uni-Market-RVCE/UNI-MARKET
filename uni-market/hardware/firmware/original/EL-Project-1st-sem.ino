#include <SoftwareSerial.h>

SoftwareSerial BT(10, 11); // RX, TX

const int relay1 = 3; // Controls Lock 1
const int relay2 = 4; // Controls Lock 2

void setup() {
  pinMode(relay1, OUTPUT);
  pinMode(relay2, OUTPUT);

  // Most 2-channel relay modules are Active-LOW (HIGH = OFF/Locked)
  digitalWrite(relay1, HIGH);
  digitalWrite(relay2, HIGH);

  BT.begin(9600);
}

void loop() {
  if (BT.available()) {
    char cmd = BT.read();

    if (cmd == '1') {
      // Unlock Door 1 for 10 seconds
      digitalWrite(relay1, LOW);
      delay(5000);
      digitalWrite(relay1, HIGH);
    } 
    else if (cmd == '2') {
      // Unlock Door 2 for 10 seconds
      digitalWrite(relay2, LOW);
      delay(5000);
      digitalWrite(relay2, HIGH);
    } 
    else if (cmd == '3') {
      // Unlock BOTH doors for 10 seconds
      digitalWrite(relay1, LOW);
      digitalWrite(relay2, LOW);
      delay(5000);
      digitalWrite(relay1, HIGH);
      digitalWrite(relay2, HIGH);
    }
  }
}