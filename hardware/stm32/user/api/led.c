#include "led.h"

/*
 * LED 初始化：将 PA3(红) / PA4(黄) / PA5(绿) 配置为推挽输出（高电平点亮）
 */
void LED_Config(void)
{
	GPIO_InitTypeDef GPIO_LED = {0};

	RCC_APB2PeriphClockCmd(RCC_APB2Periph_GPIOA, ENABLE);

	GPIO_LED.GPIO_Mode = GPIO_Mode_Out_PP;
	GPIO_LED.GPIO_Pin = GPIO_Pin_3 | GPIO_Pin_4 | GPIO_Pin_5;
	GPIO_LED.GPIO_Speed = GPIO_Speed_50MHz;
	GPIO_Init(GPIOA, &GPIO_LED);

	// 默认关闭所有灯
	LED1_OFF;
	LED2_OFF;
	LED3_OFF;
}
