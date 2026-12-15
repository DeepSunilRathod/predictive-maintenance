#include <WiFi.h>
#include <HTTPClient.h>
#include <Wire.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <math.h>

// Tullu ESP32 telemetry template.
// IMPORTANT: replace Wi-Fi values, backend IP and optional API key.
// The backend endpoint MUST end in /api/sensors/data.

const char* WIFI_SSID = "YOUR_HOTSPOT_SSID";
const char* WIFI_PASSWORD = "YOUR_HOTSPOT_PASSWORD";
const char* SERVER_URL = "http://YOUR_LAPTOP_HOTSPOT_IP:8000/api/sensors/data";
const char* DEVICE_API_KEY = ""; // Match backend DEVICE_API_KEY, or leave blank if disabled.
const char* MOTOR_ID = "MOTOR-001";

#define ONE_WIRE_BUS 4
#define HALL_SENSOR_PIN 27
#define ACS_PIN 34
#define SDA_PIN 32
#define SCL_PIN 33

const unsigned int PULSES_PER_REVOLUTION = 2;
const unsigned long MIN_PULSE_GAP_US = 11000;
volatile unsigned long pulseCount = 0;
volatile unsigned long lastPulseUs = 0;
portMUX_TYPE rpmMux = portMUX_INITIALIZER_UNLOCKED;
unsigned long previousMillis = 0;

OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature temperatureSensor(&oneWire);

#define ADXL345_ADDRESS 0x53
const float GRAVITY = 9.80665;
const float ACCEL_SCALE = 0.0039 * GRAVITY;
const int VIBRATION_SAMPLES = 200; // 200 samples at configured 200 Hz ~= 1 second.
const unsigned long VIBRATION_SAMPLE_TIMEOUT_US = 20000;
bool accelReady = false;

const float SENSITIVITY = 0.100;
const float DIVIDER_RATIO = 22.0 / 37.0;
const float CALIBRATION_FACTOR = 0.438;

void IRAM_ATTR countPulse() {
  unsigned long now = micros();
  portENTER_CRITICAL_ISR(&rpmMux);
  if (lastPulseUs == 0 || (unsigned long)(now - lastPulseUs) >= MIN_PULSE_GAP_US) {
    pulseCount++;
    lastPulseUs = now;
  }
  portEXIT_CRITICAL_ISR(&rpmMux);
}

float readRPM(unsigned long &pulsesInWindow) {
  unsigned long currentMillis = millis();
  portENTER_CRITICAL(&rpmMux);
  pulsesInWindow = pulseCount;
  pulseCount = 0;
  portEXIT_CRITICAL(&rpmMux);
  unsigned long elapsedMillis = currentMillis - previousMillis;
  previousMillis = currentMillis;
  if (elapsedMillis == 0) return 0;
  return (pulsesInWindow * 60000.0) / (PULSES_PER_REVOLUTION * elapsedMillis);
}

bool writeADXLRegister(byte reg, byte value) {
  Wire.beginTransmission(ADXL345_ADDRESS);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

bool readADXLRegister(byte reg, byte &value) {
  Wire.beginTransmission(ADXL345_ADDRESS);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)ADXL345_ADDRESS, 1) != 1) return false;
  value = Wire.read();
  return true;
}

bool readADXLBlock(byte reg, byte *buffer, int length) {
  Wire.beginTransmission(ADXL345_ADDRESS);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom((int)ADXL345_ADDRESS, length) != length) return false;
  for (int i = 0; i < length; i++) buffer[i] = Wire.read();
  return true;
}

bool initializeADXL345() {
  byte deviceID = 0;
  if (!readADXLRegister(0x00, deviceID) || deviceID != 0xE5) return false;
  if (!writeADXLRegister(0x2D, 0x00)) return false;
  // DATA_FORMAT: FULL_RES=1, range= +/-8g.
  if (!writeADXLRegister(0x31, 0x0A)) return false;
  // BW_RATE: 200 Hz.
  if (!writeADXLRegister(0x2C, 0x0B)) return false;
  // POWER_CTL: measurement mode.
  if (!writeADXLRegister(0x2D, 0x08)) return false;
  delay(20);
  return true;
}

// Returns per-axis AC acceleration RMS after removing each axis mean/gravity.
// Units: m/s^2 RMS. This is NOT ISO vibration velocity in mm/s.
bool readVibration(float &vibrationX, float &vibrationY, float &vibrationZ) {
  if (!accelReady) return false;
  double sumX = 0, sumY = 0, sumZ = 0;
  double sumSquaresX = 0, sumSquaresY = 0, sumSquaresZ = 0;

  for (int i = 0; i < VIBRATION_SAMPLES; i++) {
    byte status = 0;
    unsigned long waitStart = micros();
    while (true) {
      if (!readADXLRegister(0x30, status)) return false;
      if (status & 0x80) break;
      if ((unsigned long)(micros() - waitStart) > VIBRATION_SAMPLE_TIMEOUT_US) return false;
      delayMicroseconds(100);
    }
    byte buffer[6];
    if (!readADXLBlock(0x32, buffer, 6)) {
      accelReady = false;
      return false;
    }
    int16_t xRaw = (int16_t)((uint16_t)buffer[0] | ((uint16_t)buffer[1] << 8));
    int16_t yRaw = (int16_t)((uint16_t)buffer[2] | ((uint16_t)buffer[3] << 8));
    int16_t zRaw = (int16_t)((uint16_t)buffer[4] | ((uint16_t)buffer[5] << 8));
    float x = xRaw * ACCEL_SCALE;
    float y = yRaw * ACCEL_SCALE;
    float z = zRaw * ACCEL_SCALE;
    sumX += x; sumY += y; sumZ += z;
    sumSquaresX += x * x; sumSquaresY += y * y; sumSquaresZ += z * z;
  }

  double meanX = sumX / VIBRATION_SAMPLES;
  double meanY = sumY / VIBRATION_SAMPLES;
  double meanZ = sumZ / VIBRATION_SAMPLES;
  double varianceX = sumSquaresX / VIBRATION_SAMPLES - meanX * meanX;
  double varianceY = sumSquaresY / VIBRATION_SAMPLES - meanY * meanY;
  double varianceZ = sumSquaresZ / VIBRATION_SAMPLES - meanZ * meanZ;
  if (varianceX < 0) varianceX = 0;
  if (varianceY < 0) varianceY = 0;
  if (varianceZ < 0) varianceZ = 0;
  vibrationX = sqrt(varianceX);
  vibrationY = sqrt(varianceY);
  vibrationZ = sqrt(varianceZ);
  return true;
}

float readCurrentRMS() {
  const int samples = 4000;
  double sum = 0, sumSquares = 0;
  for (int i = 0; i < samples; i++) {
    int adc = analogRead(ACS_PIN);
    float espVoltage = (adc / 4095.0) * 3.3;
    sum += espVoltage;
    sumSquares += espVoltage * espVoltage;
    delayMicroseconds(200);
  }
  float averageVoltage = sum / samples;
  float meanSquare = sumSquares / samples;
  float acSquare = meanSquare - averageVoltage * averageVoltage;
  if (acSquare < 0) acSquare = 0;
  float sensorACVoltage = sqrt(acSquare) / DIVIDER_RATIO;
  float current = (sensorACVoltage / SENSITIVITY) * CALIBRATION_FACTOR;
  if (current < 0.10) current = 0;
  return current;
}

float readTemperature() {
  float value = temperatureSensor.getTempCByIndex(0);
  if (value == DEVICE_DISCONNECTED_C || value < -55 || value > 125) return NAN;
  return value;
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  Serial.println("Connecting to WiFi...");
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long startTime = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startTime < 15000) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("ESP32 IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.println("WiFi unavailable; will retry.");
  }
}

String jsonNumber(float value, int decimals) {
  if (isnan(value) || isinf(value)) return "null";
  return String(value, decimals);
}

void sendSensorData(float temperature, float current, float vibrationX,
                    float vibrationY, float vibrationZ, float rpm) {
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("WiFi disconnected; packet not sent.");
    return;
  }
  HTTPClient http;
  http.setTimeout(5000);
  if (!http.begin(SERVER_URL)) {
    Serial.println("HTTP initialization failed.");
    return;
  }
  http.addHeader("Content-Type", "application/json");
  if (strlen(DEVICE_API_KEY) > 0) http.addHeader("X-Device-Api-Key", DEVICE_API_KEY);

  String json = "{";
  json += "\"motor_id\":\"" + String(MOTOR_ID) + "\",";
  json += "\"temperature\":" + jsonNumber(temperature, 2) + ",";
  json += "\"current\":" + jsonNumber(current, 3) + ",";
  json += "\"vibration\":null,";
  json += "\"vibration_x\":" + jsonNumber(vibrationX, 3) + ",";
  json += "\"vibration_y\":" + jsonNumber(vibrationY, 3) + ",";
  json += "\"vibration_z\":" + jsonNumber(vibrationZ, 3) + ",";
  json += "\"rpm\":" + jsonNumber(rpm, 1) + ",";
  json += "\"source\":\"real\"}";
  Serial.println("Sending JSON:");
  Serial.println(json);
  int responseCode = http.POST(json);
  Serial.printf("HTTP response: %d\n", responseCode);
  if (responseCode > 0) Serial.println(http.getString());
  else Serial.println(http.errorToString(responseCode));
  http.end();
}

void setup() {
  Serial.begin(115200);
  delay(1000);
  Serial.println("\nTULLU PREDICTIVE MAINTENANCE TELEMETRY");
  pinMode(HALL_SENSOR_PIN, INPUT_PULLUP);
  analogReadResolution(12);
  pinMode(ACS_PIN, INPUT);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.setClock(400000);
  Wire.setTimeOut(50);
  temperatureSensor.begin();
  temperatureSensor.setResolution(12);
  temperatureSensor.setWaitForConversion(false);
  temperatureSensor.requestTemperatures();
  accelReady = initializeADXL345();
  Serial.println(accelReady ? "ADXL345 initialized." : "ADXL345 unavailable.");
  attachInterrupt(digitalPinToInterrupt(HALL_SENSOR_PIN), countPulse, FALLING);
  connectWiFi();
  portENTER_CRITICAL(&rpmMux);
  pulseCount = 0;
  lastPulseUs = 0;
  portEXIT_CRITICAL(&rpmMux);
  previousMillis = millis();
  Serial.println("System initialized.");
}

void loop() {
  connectWiFi();
  float vibrationX = NAN, vibrationY = NAN, vibrationZ = NAN;
  bool vibrationOK = readVibration(vibrationX, vibrationY, vibrationZ);
  float current = readCurrentRMS();
  float temperature = readTemperature();
  temperatureSensor.requestTemperatures();
  unsigned long pulses = 0;
  float rpm = readRPM(pulses);

  Serial.println("\n========== MOTOR PARAMETERS ==========");
  Serial.print("Surface temperature: "); Serial.println(jsonNumber(temperature, 2));
  Serial.print("Current: "); Serial.print(current, 3); Serial.println(" A");
  Serial.print("RPM (unvalidated channel): "); Serial.println(rpm, 1);
  Serial.print("Hall pulses: "); Serial.println(pulses);
  if (vibrationOK) {
    Serial.print("Acceleration RMS X: "); Serial.println(vibrationX, 3);
    Serial.print("Acceleration RMS Y: "); Serial.println(vibrationY, 3);
    Serial.print("Acceleration RMS Z: "); Serial.println(vibrationZ, 3);
  } else {
    Serial.println("Vibration unavailable; sending null axes.");
  }
  sendSensorData(temperature, current,
                 vibrationOK ? vibrationX : NAN,
                 vibrationOK ? vibrationY : NAN,
                 vibrationOK ? vibrationZ : NAN,
                 rpm);
  delay(100);
}
