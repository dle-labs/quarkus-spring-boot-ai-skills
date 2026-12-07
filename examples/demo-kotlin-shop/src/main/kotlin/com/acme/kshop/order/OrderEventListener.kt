package com.acme.kshop.order

import org.slf4j.LoggerFactory
import org.springframework.kafka.annotation.KafkaListener
import org.springframework.stereotype.Component

@Component
class OrderEventListener {
    private val log = LoggerFactory.getLogger(javaClass)

    @KafkaListener(topics = ["order-events"], groupId = "notifications")
    fun onEvent(event: OrderEvent) {
        log.info("order {} is now {}", event.orderId, event.status)
    }
}
