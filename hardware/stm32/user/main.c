#include "main.h"
#include "stdlib.h"
#include "stm32f10x_usart.h"

// LED状态 0=关 1=开
u8 led_state = 0;

// 统一处理灯光控制与心跳指令（USART3=ESP32 与 USART1=JDY-31 共用）
static void handle_light_cmd(const char *cmd)
{
	if(strstr(cmd, "ping") != NULL)
	{
		Serial_SendString("pong\n");
		return;
	}
	/* 舵机角度指令：motor=0 ~ motor=180；motor=999 表示来回挥手摆动 3 次 */
	{
		const char *p = strstr(cmd, "motor=");
		if(p != NULL)
		{
			int angle = atoi(p + 6);
			if(angle == 999)
			{
				Servo_Wave(3);
				return;
			}
			if(angle < 0) angle = 0;
			if(angle > 180) angle = 180;
			Servo_SetAngle((uint16_t)angle);
			return;
		}
	}
	if(strstr(cmd, "red") != NULL || strstr(cmd, "RED") != NULL)
	{
		LED1_ON; LED2_OFF; LED3_OFF;
		led_state = 1;
		Serial_SendString("red\n");
		USART1_SendString("red\n");
	}
	else if(strstr(cmd, "yellow") != NULL || strstr(cmd, "YELLOW") != NULL)
	{
		LED1_OFF; LED2_ON; LED3_OFF;
		led_state = 1;
		Serial_SendString("yellow\n");
		USART1_SendString("yellow\n");
	}
	else if(strstr(cmd, "green") != NULL || strstr(cmd, "GREEN") != NULL)
	{
		LED1_OFF; LED2_OFF; LED3_ON;
		led_state = 1;
		Serial_SendString("green\n");
		USART1_SendString("green\n");
	}
	else if(strstr(cmd, "off") != NULL || strstr(cmd, "OFF") != NULL)
	{
		LED1_OFF; LED2_OFF; LED3_OFF;
		led_state = 0;
		Serial_SendString("off\n");
		USART1_SendString("off\n");
	}
}

int main()
{
	JTAG_SWD_Config();
	LED_Config();                    // PA3=红灯  PA4=黄灯  PA5=绿灯
	Servo_Init();                    // PA0=舵机 PWM (TIM2_CH1, 50Hz, 默认 90°)
	USART1_Config(9600);             // USART1: JDY-31 无线蓝牙串口模块 (PA9=TX, PA10=RX, 9600)
	Serial_Init();                   // USART3: ESP32 WiFi 串口桥接 (PB10=TX, PB11=RX, 9600)

	while(1)
	{
		static uint16_t hb_tick = 0;

		// 1. 检测 ESP32 (USART3: PB10/PB11) 发来的指令
		if(Serial_GetRxPacket_RxFlag() == 1)
		{
			handle_light_cmd((char *)Serial_RxPacket);
		}

		// 2. 检测 JDY-31 (USART1: PA9/PA10) 发来的指令
		if(USART1_GetRxPacket_Flag() == 1)
		{
			handle_light_cmd((char *)USART1_RxPacket);
		}

		// 3. 每约 3 秒定时向 ESP32 (USART3) 发送心跳 hb
		Delay_ms(10);
		if(++hb_tick >= 300)
		{
			hb_tick = 0;
			Serial_SendString("hb\n");
		}
	}
}
