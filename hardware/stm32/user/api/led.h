#ifndef _LED_H_
#define _LED_H_

#include "stm32f10x.h"

// PA3=红灯(LED1)  PA4=黄灯(LED2)  PA5=绿灯(LED3)  高电平亮（共阴极）
#define LED1_ON     GPIO_SetBits(GPIOA, GPIO_Pin_3)
#define LED1_OFF    GPIO_ResetBits(GPIOA, GPIO_Pin_3)
#define LED2_ON     GPIO_SetBits(GPIOA, GPIO_Pin_4)
#define LED2_OFF    GPIO_ResetBits(GPIOA, GPIO_Pin_4)
#define LED3_ON     GPIO_SetBits(GPIOA, GPIO_Pin_5)
#define LED3_OFF    GPIO_ResetBits(GPIOA, GPIO_Pin_5)

void LED_Config(void);

#endif
