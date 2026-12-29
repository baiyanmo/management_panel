#ifndef _SERVO_H_
#define _SERVO_H_

#include "stm32f10x.h"
#include "delay.h"

/*
 * SG90 / MG996R 舵机驱动（PA0 = TIM2_CH1，50Hz PWM，周期 20ms）
 * 接线：信号线(橙/黄) -> PA0，电源正(红) -> 5V，电源负(棕) -> GND(共地)
 * 使用寄存器直接配置 TIM2，无需在 Keil 中额外添加 stm32f10x_tim.c 或 servo.c
 */

static inline void Servo_SetAngle(uint16_t angle)
{
	uint16_t pulse;
	if(angle > 180) angle = 180;
	/* 0° -> 500us (0.5ms), 90° -> 1500us (1.5ms), 180° -> 2500us (2.5ms) */
	pulse = (uint16_t)(500 + ((uint32_t)angle * 2000) / 180);
	TIM2->CCR1 = pulse;
}

static inline void Servo_Wave(uint8_t times)
{
	uint8_t i;
	for(i = 0; i < times; i++)
	{
		Servo_SetAngle(45);
		Delay_ms(350);
		Servo_SetAngle(135);
		Delay_ms(350);
	}
	Servo_SetAngle(90);
}

static inline void Servo_Init(void)
{
	GPIO_InitTypeDef gpio;

	/* 1. 开启 GPIOA 和 TIM2 时钟 */
	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA, ENABLE);
	RCC_APB1PeriphClockCmd(RCC_APB1Periph_TIM2, ENABLE);

	/* 2. PA0 配置为复用推挽输出 (TIM2_CH1) */
	gpio.GPIO_Pin   = GPIO_Pin_0;
	gpio.GPIO_Mode  = GPIO_Mode_AF_PP;
	gpio.GPIO_Speed = GPIO_Speed_50MHz;
	GPIO_Init(GPIOA, &gpio);

	/* 3. 配置 TIM2：72MHz / 72 = 1MHz (1us/tick)，ARR = 20000 - 1 (20ms = 50Hz) */
	TIM2->CR1  = 0;
	TIM2->PSC  = 72 - 1;
	TIM2->ARR  = 20000 - 1;
	TIM2->CCR1 = 1500;  /* 默认居中 90° */

	/* CH1 配置为 PWM 模式 1 (OC1M = 110) 并开启预装载 (OC1PE = 1) */
	TIM2->CCMR1 &= ~(uint16_t)0x00FF;
	TIM2->CCMR1 |= (uint16_t)(0x0068);
	/* 使能 CH1 输出 (CC1E = 1) */
	TIM2->CCER  |= (uint16_t)0x0001;
	/* 开启自动重装载预装载 (ARPE = 1)，更新寄存器并启动计数器 (CEN = 1) */
	TIM2->EGR    = (uint16_t)0x0001;
	TIM2->CR1   |= (uint16_t)0x0081;
}

#endif
