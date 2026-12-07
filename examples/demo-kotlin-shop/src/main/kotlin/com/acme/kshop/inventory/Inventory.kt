package com.acme.kshop.inventory

import jakarta.persistence.Entity
import jakarta.persistence.Id
import org.springframework.data.jpa.repository.JpaRepository
import org.springframework.stereotype.Service
import org.springframework.transaction.annotation.Transactional

@Entity
class Stock(@Id var sku: String = "", var available: Int = 0)

interface StockRepository : JpaRepository<Stock, String> {
    fun findBySku(sku: String): Stock?
}

class OutOfStockException(sku: String) : RuntimeException("Out of stock: $sku")

@Service
class InventoryService(private val stockRepository: StockRepository) {

    @Transactional
    fun reserve(sku: String, quantity: Int) {
        val stock = stockRepository.findBySku(sku) ?: throw OutOfStockException(sku)
        if (stock.available < quantity) throw OutOfStockException(sku)
        stock.available -= quantity
    }

    @Transactional
    fun release(sku: String, quantity: Int) {
        stockRepository.findBySku(sku)?.let { it.available += quantity }
    }
}
