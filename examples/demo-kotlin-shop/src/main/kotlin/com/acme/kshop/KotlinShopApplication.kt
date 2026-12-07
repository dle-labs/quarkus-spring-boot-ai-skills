package com.acme.kshop

import org.springframework.boot.autoconfigure.SpringBootApplication
import org.springframework.boot.runApplication
import org.springframework.scheduling.annotation.EnableScheduling

@SpringBootApplication
@EnableScheduling
class KotlinShopApplication

fun main(args: Array<String>) {
    runApplication<KotlinShopApplication>(*args)
}
