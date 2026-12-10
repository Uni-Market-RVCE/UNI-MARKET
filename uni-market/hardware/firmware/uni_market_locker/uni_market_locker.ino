#include <SoftwareSerial.h>

// ==========================================
// UNI-MARKET LOCKER FIRMWARE V1.0
// One locker, two independent locks
// ==========================================

SoftwareSerial BT(10, 11); // RX, TX

const uint8_t RELAY_1 = 3;
const uint8_t RELAY_2 = 4;

const uint8_t RELAY_ACTIVE = LOW;
const uint8_t RELAY_INACTIVE = HIGH;

// Activation durations
const unsigned long LOCK_1_DURATION = 10000UL;

// Provisional: preserves original firmware duration
const unsigned long LOCK_2_DURATION = 5000UL;

bool relay1Active = false;
bool relay2Active = false;

unsigned long relay1StartedAt = 0;
unsigned long relay2StartedAt = 0;

// ==========================================
// Communication
// ==========================================

void respond(const char* message) {
  BT.println(message);
  Serial.println(message);
}

// ==========================================
// Relay control
// ==========================================

void activateLock1() {
  if (relay1Active || relay2Active) {
    respond("ERROR:BUSY");
    return;
  }

  digitalWrite(RELAY_1, RELAY_ACTIVE);

  relay1Active = true;
  relay1StartedAt = millis();

  respond("ACK:1:ACTIVE");
}

void activateLock2() {
  if (relay1Active || relay2Active) {
    respond("ERROR:BUSY");
    return;
  }

  digitalWrite(RELAY_2, RELAY_ACTIVE);

  relay2Active = true;
  relay2StartedAt = millis();

  respond("ACK:2:ACTIVE");
}

// ==========================================
// Non-blocking relay timers
// ==========================================

void updateRelays() {
  unsigned long now = millis();

  if (relay1Active &&
      now - relay1StartedAt >= LOCK_1_DURATION) {

    digitalWrite(RELAY_1, RELAY_INACTIVE);
    relay1Active = false;

    respond("EVENT:1:INACTIVE");
  }

  if (relay2Active &&
      now - relay2StartedAt >= LOCK_2_DURATION) {

    digitalWrite(RELAY_2, RELAY_INACTIVE);
    relay2Active = false;

    respond("EVENT:2:INACTIVE");
  }
}

// ==========================================
// Relay status
// ==========================================

void reportStatus() {
  BT.print("STATUS:1=");
  BT.print(relay1Active ? "ACTIVE" : "INACTIVE");

  BT.print(",2=");
  BT.println(relay2Active ? "ACTIVE" : "INACTIVE");
}

// ==========================================
// Command processing
// ==========================================

void processCommand(char command) {
  switch (command) {

    case '1':
      activateLock1();
      break;

    case '2':
      activateLock2();
      break;

    case 'S':
      reportStatus();
      break;

    case 'P':
      respond("PONG:UNI_MARKET_LOCKER_V1");
      break;

    case '\r':
    case '\n':
    case ' ':
      break;

    default:
      respond("ERROR:INVALID_COMMAND");
      break;
  }
}

// ==========================================
// Initialization
// ==========================================

void setup() {
  // Preload inactive output levels before
  // configuring the relay pins as outputs.

  digitalWrite(RELAY_1, RELAY_INACTIVE);
  digitalWrite(RELAY_2, RELAY_INACTIVE);

  pinMode(RELAY_1, OUTPUT);
  pinMode(RELAY_2, OUTPUT);

  Serial.begin(9600);
  BT.begin(9600);

  respond("READY:UNI_MARKET_LOCKER_V1");
}

// ==========================================
// Main loop
// ==========================================

void loop() {
  updateRelays();

  if (BT.available()) {
    char command = BT.read();
    processCommand(command);
  }

  updateRelays();
}
