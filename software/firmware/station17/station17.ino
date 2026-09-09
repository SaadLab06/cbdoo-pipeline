/*
 * CBDOO — Station 17 controller (double-check weighing).
 * Target: Waveshare ESP32-S3-ETH-8DI-8RO (8 opto inputs 24 V + 8 relays), DIN rail.
 *
 * WHAT THIS BOARD OWNS
 *   - the metering gate that releases exactly one pouch per cycle (buffer belt, step 16)
 *   - the two-axis pusher that sweeps the weighed pouch onto the output belt
 *   - the tricolour verdict lamp
 *   - two photocells: pouch-arrived, and buffer-full
 * It does NOT own the verdict. The PC decides pass/fail; this board asks and obeys.
 * That split matters: tolerance changes are a config edit on the PC, not a reflash of a
 * board bolted inside a cabinet.
 *
 * ================= WHAT IS A GUESS AND MUST BE CALIBRATED =====================
 * Every constant in the CALIBRATE block below. Pin numbers depend on how the cabinet
 * gets wired; timings depend on the actual cylinders, the actual belt speed and how long
 * the Radwag really takes to settle with a pouch dropped onto its plate. Nothing here
 * has ever driven a real actuator. Bring it up with the pusher disconnected first.
 * =============================================================================
 */

#include <WiFi.h>
#include <HTTPClient.h>

// ---------------------------------------------------------------- CALIBRATE ----
const char *WIFI_SSID = "CBDOO";
const char *WIFI_PASS = "";
const char *LINE_HOST = "http://192.168.1.10:8000";

const int PIN_PHOTO_ARRIVED = 4;   // pouch has landed on the dead plate
const int PIN_PHOTO_BUFFER_FULL = 5;
const int PIN_GATE      = 10;      // relay -> metering gate solenoid
const int PIN_PUSH_Z    = 11;      // relay -> Z cylinder (lip down behind the pouch)
const int PIN_PUSH_X    = 12;      // relay -> X cylinder (sweep)
const int PIN_LAMP_GREEN  = 13;
const int PIN_LAMP_RED    = 14;
const int PIN_LAMP_AMBER  = 15;    // also the buffer-overflow "pause 10 s" lamp
const int PIN_QR_RX = 17;          // GM805-L / FM430 UART
const int PIN_QR_TX = 18;

const uint32_t T_SETTLE_MS     = 1800;  // scale stabilisation; Radwag WTC 600 spec is 2 s
const uint32_t T_Z_DOWN_MS     = 250;
const uint32_t T_X_SWEEP_MS    = 400;
const uint32_t T_X_RETURN_MS   = 400;
const uint32_t T_GATE_OPEN_MS  = 220;   // long enough for one pouch, short enough for one
const uint32_t T_QR_TIMEOUT_MS = 1500;
const uint32_t T_HTTP_TIMEOUT_MS = 2000;
// -------------------------------------------------------------------------------

enum State { IDLE, RELEASING, WAITING_ARRIVAL, READING_QR, WEIGHING, VERDICT, PUSHING };
State state = IDLE;
uint32_t t_state = 0;
String qr;
bool lastVerdictPass = false;

void enter(State s) { state = s; t_state = millis(); }
uint32_t elapsed()  { return millis() - t_state; }

void lamp(bool g, bool r, bool a) {
  digitalWrite(PIN_LAMP_GREEN, g);
  digitalWrite(PIN_LAMP_RED, r);
  digitalWrite(PIN_LAMP_AMBER, a);
}

/* Ask the PC for the verdict. A network failure is treated as a reject: a pouch that
 * cannot be verified must not reach the sealer. Failing closed is the only safe default
 * when the thing being protected is what the customer receives. */
bool askVerdict(const String &code, float grams) {
  HTTPClient http;
  http.setTimeout(T_HTTP_TIMEOUT_MS);
  http.begin(String(LINE_HOST) + "/station/doublecheck");
  http.addHeader("Content-Type", "application/json");
  String body = "{\"qr\":\"" + code + "\",\"grams\":" + String(grams, 2) + "}";
  int rc = http.POST(body);
  String resp = http.getString();
  http.end();
  if (rc != 200) return false;
  return resp.indexOf("\"pass\":true") >= 0;
}

/* The scale is on the PC's serial port, not this board's — the PC already runs a bridge
 * thread per scale and owns the stability latch. This board only asks "what is it now".
 * One place parses scale protocol, and it is the place that is easy to change. */
float readWeight() {
  HTTPClient http;
  http.setTimeout(T_HTTP_TIMEOUT_MS);
  http.begin(String(LINE_HOST) + "/scale/check17");
  int rc = http.GET();
  float g = (rc == 200) ? http.getString().toFloat() : -1.0f;
  http.end();
  return g;
}

String readQR() {
  String out;
  uint32_t deadline = millis() + T_QR_TIMEOUT_MS;
  while (millis() < deadline) {
    while (Serial1.available()) {
      char c = Serial1.read();
      if (c == '\r' || c == '\n') { if (out.length()) return out; }
      else out += c;
    }
    delay(2);
  }
  return "";   // unreadable -> ejected by default, same exit as a NOK pouch
}

void setup() {
  Serial.begin(115200);
  Serial1.begin(9600, SERIAL_8N1, PIN_QR_RX, PIN_QR_TX);
  pinMode(PIN_PHOTO_ARRIVED, INPUT_PULLUP);
  pinMode(PIN_PHOTO_BUFFER_FULL, INPUT_PULLUP);
  for (int p : {PIN_GATE, PIN_PUSH_Z, PIN_PUSH_X,
                PIN_LAMP_GREEN, PIN_LAMP_RED, PIN_LAMP_AMBER}) {
    pinMode(p, OUTPUT);
    digitalWrite(p, LOW);
  }
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  lamp(false, false, true);
  for (int i = 0; i < 40 && WiFi.status() != WL_CONNECTED; i++) delay(250);
  lamp(false, false, false);
}

void loop() {
  // Buffer overflow: amber asks the filler to pause ~10 s. A graceful cap, never a stop.
  bool bufferFull = digitalRead(PIN_PHOTO_BUFFER_FULL) == LOW;

  switch (state) {

    case IDLE:
      lamp(false, false, bufferFull);
      digitalWrite(PIN_GATE, HIGH);        // release exactly one pouch
      enter(RELEASING);
      break;

    case RELEASING:
      if (elapsed() >= T_GATE_OPEN_MS) {
        digitalWrite(PIN_GATE, LOW);
        enter(WAITING_ARRIVAL);
      }
      break;

    case WAITING_ARRIVAL:
      if (digitalRead(PIN_PHOTO_ARRIVED) == LOW) enter(READING_QR);
      else if (elapsed() > 8000) enter(IDLE);   // buffer empty; try again
      break;

    case READING_QR:
      qr = readQR();
      enter(WEIGHING);
      break;

    case WEIGHING:
      // Wait out the settle window before reading: the pouch has just slid onto the
      // plate and a 0.01 g scale is still ringing.
      if (elapsed() >= T_SETTLE_MS) {
        float g = readWeight();
        lastVerdictPass = (qr.length() > 0) && (g > 0) && askVerdict(qr, g);
        enter(VERDICT);
      }
      break;

    case VERDICT:
      lamp(lastVerdictPass, !lastVerdictPass, false);
      digitalWrite(PIN_PUSH_Z, HIGH);      // lip down behind the pouch
      if (elapsed() >= T_Z_DOWN_MS) {
        digitalWrite(PIN_PUSH_X, HIGH);    // sweep — forward to the sealer either way;
                                           // a NOK pouch is diverted by the reject flap
        enter(PUSHING);
      }
      break;

    case PUSHING:
      if (elapsed() >= T_X_SWEEP_MS) {
        digitalWrite(PIN_PUSH_X, LOW);
        digitalWrite(PIN_PUSH_Z, LOW);
        if (elapsed() >= T_X_SWEEP_MS + T_X_RETURN_MS) {
          lamp(false, false, false);
          qr = "";
          enter(IDLE);
        }
      }
      break;
  }
}
