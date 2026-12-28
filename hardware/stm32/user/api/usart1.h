#ifndef	_USART1_H_
#define	_USART1_H_

#include "stm32f10x.h"

// USART1 (PA9=TX, PA10=RX) 接 JDY-31 蓝牙模块
extern uint8_t USART1_RxPacket[100];

void USART1_Config(uint32_t brr);
void USART1_SendString(const char *str);
uint8_t USART1_GetRxPacket_Flag(void);

#endif
