// Arduino MEGA 2560 - Cift BTS7960 QR Takip Surucusu (Enkodersiz Acik Cevrim)
#define L_RPWM 5
#define L_LPWM 6
#define L_REN  22
#define L_LEN  23

#define R_RPWM 9
#define R_LPWM 10
#define R_REN  24
#define R_LEN  25

// Python tarafindaki MAX_PWM + 10 degerinden BUYUK veya ESIT olmali
const int MAX_SAFE_PWM = 190;

// Komut gelmezse bu sureden sonra motorlari durdur (ms)
const unsigned long CMD_TIMEOUT_MS = 500;

int leftPwm = 0;
int rightPwm = 0;
int rxState = 0;
int rxVal1 = 0;
int rxVal2 = 0;
unsigned long lastCmdMs = 0;

void stopAll() {
  analogWrite(L_RPWM, 0);
  analogWrite(L_LPWM, 0);
  analogWrite(R_RPWM, 0);
  analogWrite(R_LPWM, 0);
}

void setup() {
  Serial.begin(115200);

  pinMode(L_RPWM, OUTPUT);
  pinMode(L_LPWM, OUTPUT);
  pinMode(R_RPWM, OUTPUT);
  pinMode(R_LPWM, OUTPUT);

  pinMode(L_REN, OUTPUT);
  pinMode(L_LEN, OUTPUT);
  pinMode(R_REN, OUTPUT);
  pinMode(R_LEN, OUTPUT);

  digitalWrite(L_REN, HIGH);
  digitalWrite(L_LEN, HIGH);
  digitalWrite(R_REN, HIGH);
  digitalWrite(R_LEN, HIGH);

  stopAll();
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '<') {
      rxState = 1;
      rxVal1 = 0;
      rxVal2 = 0;
    } else if (c == ',' && rxState == 1) {
      rxState = 2;
    } else if (c == '>' && rxState == 2) {
      leftPwm = constrain(rxVal1, 0, MAX_SAFE_PWM);
      rightPwm = constrain(rxVal2, 0, MAX_SAFE_PWM);
      lastCmdMs = millis();
      rxState = 0;
    } else if (c >= '0' && c <= '9') {
      if (rxState == 1) rxVal1 = rxVal1 * 10 + (c - '0');
      else if (rxState == 2) rxVal2 = rxVal2 * 10 + (c - '0');
    }
  }

  // Komut gelmezse guvenli sekilde dur
  if (millis() - lastCmdMs > CMD_TIMEOUT_MS) {
    leftPwm = 0;
    rightPwm = 0;
  }

  analogWrite(L_RPWM, leftPwm);
  analogWrite(L_LPWM, 0);
  analogWrite(R_RPWM, rightPwm);
  analogWrite(R_LPWM, 0);
}
