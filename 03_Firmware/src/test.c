// SPDX-License-Identifier: MIT
// Copyright (c) 2026 Kenobi
/* R0 BLE bench beacon, nRF52832-QFAA, standalone or legacy offset selected by linker.
 * No SoftDevice calls, storage writes, connections or location services.
 * Uses the device and CMSIS headers from Nordic nRF5 SDK 17.1.0.
 */
#include "nrf.h"
#include <stdint.h>
#define R32(a) (*(volatile uint32_t *)(uintptr_t)(a))
#define MASK24 0x00ffffffu
#define RTC NRF_RTC1
#define C NRF_CLOCK
#define RF NRF_RADIO
#define WD NRF_WDT
#define FEED 0x6e524635u
#define SLEEPING 0x51ee0001u
#define DIAG ((volatile struct diag *)0x20008000u)
struct diag {
    uint32_t magic, state, boot, cause, sent, seconds, ticks, calibrated;
    uint32_t channel[3], fault, started_at, wdt_ticks, woke, late;
};
static volatile uint32_t tick, done, radio;
static uint8_t packet[39] __attribute__((aligned(4)));
extern uint32_t _bss_start, _bss_end;
void startup(void) __attribute__((noreturn));
static void error(void) __attribute__((noreturn));
static void rtc_irq(void), clock_irq(void), radio_irq(void);
__attribute__((section(".vectors"), used))
const uintptr_t vector[64] = {
    [0]=0x20010000, [1]=(uintptr_t)startup,
    [2 ... 15]=(uintptr_t)error,
    [16]=(uintptr_t)clock_irq, [17]=(uintptr_t)radio_irq,
    [18 ... 32]=(uintptr_t)error, [33]=(uintptr_t)rtc_irq,
    [34 ... 63]=(uintptr_t)error
};
static void error(void) {
    DIAG->fault=0xf1000000u|__get_IPSR();
    __disable_irq();
    for (;;) __WFI();  /* A stalled main loop is recovered by the watchdog. */
}
static void rtc_irq(void) {
    RTC->EVENTS_COMPARE[0]=0;
    (void)RTC->EVENTS_COMPARE[0];
    tick=1; __SEV();
}
static void clock_irq(void) {
    if (C->EVENTS_DONE) {
        C->EVENTS_DONE=0; (void)C->EVENTS_DONE;
        done=1; __SEV();
    }
}
static void radio_irq(void) {
    RF->EVENTS_DISABLED=0; (void)RF->EVENTS_DISABLED;
    radio=1; __SEV();
}
static void wait_for(volatile uint32_t *flag) {
    while (!*flag) { __DSB(); __WFE(); }
}
static void sleep_to(uint32_t end) {
    tick=0;
    RTC->CC[0]=end & MASK24;
    uint32_t diff=(end-RTC->COUNTER)&MASK24;
    if (diff<4 || diff>0x7fffffu) {DIAG->late++; return;}
    wait_for(&tick);
}
static uint32_t rand32(void) {
    uint32_t value=0;
    for (int i=0;i<4;i++) {
        while (!NRF_RNG->EVENTS_VALRDY) {}
        NRF_RNG->EVENTS_VALRDY=0;
        value=(value<<8) | NRF_RNG->VALUE;
    }
    return value;
}
static void put32(uint8_t *p,uint32_t value) {
    for(unsigned i=0;i<4;i++) {p[i]=(uint8_t)value; value>>=8;}
}
static void prepare(uint32_t session) {
    /* Static random address, local name, test manufacturer ID, random boot
     * nonce, elapsed seconds and latched reset source. 31 bytes of AD data. */
    static const uint8_t data[39] = {
        0x42,37, 0,0,0,0,0,0,
        2,1,6, 12,9,'R','0','-','B','L','E','-','T','E','S','T',
        14,0xff,0xff,0xff,'R','0',0,0,0,0,0,0,0,0,0
    };
    for(unsigned i=0;i<sizeof data;i++)packet[i]=data[i];
    /* Per-boot static random address for the bench. */
    put32(packet+2,rand32());
    uint32_t hi=rand32();
    packet[6]=(uint8_t)hi;
    packet[7]=(uint8_t)((hi>>8)|0xc0);
    packet[7]=(packet[7]&0xfc)|1;
    put32(packet+30,session);
    packet[38]=(uint8_t)DIAG->cause;
    RF->POWER=1;
    RF->TXPOWER=0; RF->MODE=RADIO_MODE_MODE_Ble_1Mbit;
    RF->MODECNF0=RADIO_MODECNF0_RU_Fast;
    RF->PCNF0=0x108; RF->PCNF1=0x02030025;
    RF->BASE0=0x89bed600; RF->PREFIX0=0x8e; RF->TXADDRESS=0;
    RF->CRCCNF=0x103; RF->CRCPOLY=0x65b; RF->CRCINIT=0x555555;
    RF->PACKETPTR=(uint32_t)packet;
    RF->SHORTS=RADIO_SHORTS_READY_START_Msk|RADIO_SHORTS_END_DISABLE_Msk;
    RF->EVENTS_DISABLED=0; RF->INTENSET=RADIO_INTENSET_DISABLED_Msk;
}
static void advertise(uint32_t sec) {
    put32(packet+34,sec);
    for (unsigned j=0;j<3;j++) {
        static const uint8_t f[3]={2,26,80};
        DIAG->state=37+j;
        RF->FREQUENCY=f[j]; RF->DATAWHITEIV=37+j;
        radio=0; RF->EVENTS_END=0;
        __DMB(); RF->TASKS_TXEN=1; wait_for(&radio);
        if (!RF->EVENTS_END) error();
        DIAG->channel[j]++;
    }
}
void startup(void) {
    __disable_irq();
    SCB->VTOR=(uintptr_t)vector; __DSB(); __ISB();
    SysTick->CTRL=0;
    NVIC->ICER[0]=~0u; NVIC->ICER[1]=~0u;
    NVIC->ICPR[0]=~0u; NVIC->ICPR[1]=~0u;
    __set_BASEPRI(0);
    for(volatile uint32_t *q=&_bss_start;q<&_bss_end;q++)*q=0;
    for(unsigned i=0;i<sizeof(struct diag)/4;i++)R32(0x20008000u+i*4)=0;
    DIAG->magic=0x524f4c31u;
    DIAG->state=1; DIAG->cause=NRF_POWER->RESETREAS;
    NRF_POWER->RESETREAS=DIAG->cause;
    /* A software reset can leave the boot watchdog running. */
    if (!WD->RUNSTATUS) {
        WD->CRV=30u*32768u-1; WD->RREN=1; WD->CONFIG=1; WD->TASKS_START=1;
    }
    WD->RR[0]=FEED;
    DIAG->wdt_ticks=WD->CRV;
    NRF_POWER->TASKS_LOWPWR=1;
    /* Use the reset-default regulator, independent of optional DC/DC parts. */
    C->INTENCLR=~0u;
    C->EVENTS_DONE=0; C->EVENTS_CTTO=0; C->CTIV=0;
    R32(0x4000053c)=(R32(0x10000244)>>13)&7;
    C->LFCLKSRC=0;
    C->EVENTS_LFCLKSTARTED=0; C->TASKS_LFCLKSTART=1;
    while (!(C->LFCLKSTAT & 0x10000u)) {}
    DIAG->state=2;
    RTC->TASKS_STOP=1; RTC->PRESCALER=0; RTC->TASKS_CLEAR=1;
    RTC->EVENTS_COMPARE[0]=0; RTC->INTENSET=RTC_INTENSET_COMPARE0_Msk;
    RTC->TASKS_START=1;
    NRF_RNG->CONFIG=1; NRF_RNG->EVENTS_VALRDY=0; NRF_RNG->TASKS_START=1;
    uint32_t r=rand32();
    DIAG->boot=r;
    if (!r)r=0x9e3779b9u;
    prepare(DIAG->boot);
    NRF_RNG->TASKS_STOP=1;
    C->INTENSET=CLOCK_INTENSET_DONE_Msk;
    NVIC_EnableIRQ(RTC1_IRQn);
    NVIC_EnableIRQ(POWER_CLOCK_IRQn);
    NVIC_EnableIRQ(RADIO_IRQn);
    __enable_irq();
    uint32_t start=RTC->COUNTER;
    uint32_t last=start, seconds=0, fraction=0;
    DIAG->started_at=start;
    for (;;) {
        uint32_t now=RTC->COUNTER;
        DIAG->woke++;
        fraction+=(now-last)&MASK24; last=now;
        seconds+=fraction>>15; fraction&=32767;
        DIAG->state=3;
        C->EVENTS_HFCLKSTARTED=0;
        C->TASKS_HFCLKSTART=1;
        /* Allow >1 ms for the 32 MHz crystal before using RADIO, including
         * parts susceptible to early HFCLKSTARTED (nRF52832 anomaly 68). */
        sleep_to(RTC->COUNTER+36u);
        while ((C->HFCLKSTAT&0x10001u)!=0x10001u) {}
        if ((DIAG->sent&7u)==0) {
            DIAG->state=4;
            /* nRF52832 anomaly 192, LFRC calibration during System ON idle. */
            R32(0x40000c34)=2;
            done=0; C->EVENTS_DONE=0; C->TASKS_CAL=1;
            wait_for(&done);
            R32(0x40000c34)=0;
            DIAG->calibrated++;
        }
        advertise(seconds);
        C->TASKS_HFCLKSTOP=1;
        DIAG->sent++; DIAG->seconds=seconds; DIAG->ticks=now;
        /* Only a completed three-channel event permits a watchdog reload. */
        WD->RR[0]=FEED;
        r^=r<<13; r^=r>>17; r^=r<<5;
        DIAG->state=SLEEPING;
        sleep_to(now+32768u+(r%328u));
    }
}

