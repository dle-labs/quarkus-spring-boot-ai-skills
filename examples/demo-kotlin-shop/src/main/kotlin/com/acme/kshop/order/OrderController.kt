package com.acme.kshop.order

import jakarta.validation.Valid
import org.springframework.web.bind.annotation.*

@RestController
@RequestMapping("/api/orders")
class OrderController(private val orderService: OrderService) {

    @PostMapping
    fun place(@Valid @RequestBody request: PlaceOrderRequest): Order = orderService.placeOrder(request)

    @GetMapping("/{id}")
    fun get(@PathVariable id: Long) = orderService.getOrder(id)

    @DeleteMapping("/{id}")
    fun cancel(@PathVariable id: Long) {
        orderService.cancel(id)
    }
}
