package com.acme.kshop.payment

import org.springframework.cloud.openfeign.FeignClient
import org.springframework.web.bind.annotation.PostMapping
import org.springframework.web.bind.annotation.RequestBody
import java.math.BigDecimal

data class ChargeRequest(val orderId: Long, val amount: BigDecimal)

/** Calls the external payment provider. */
@FeignClient(name = "payment-api", url = "\${payment.url}")
interface PaymentClient {
    @PostMapping("/v1/charges")
    fun charge(@RequestBody request: ChargeRequest)
}
