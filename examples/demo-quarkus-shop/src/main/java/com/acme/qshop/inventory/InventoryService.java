package com.acme.qshop.inventory;

import io.quarkus.runtime.StartupEvent;
import io.quarkus.vertx.ConsumeEvent;
import jakarta.enterprise.context.ApplicationScoped;
import jakarta.enterprise.event.Observes;
import jakarta.inject.Inject;
import jakarta.transaction.Transactional;

@ApplicationScoped
public class InventoryService {

    @Inject
    StockRepository stockRepository;

    @Transactional
    public void reserve(String sku, int quantity) {
        Stock stock = stockRepository.findBySku(sku).orElseThrow(() -> new OutOfStockException(sku));
        if (stock.available < quantity) {
            throw new OutOfStockException(sku);
        }
        stock.available -= quantity;
    }

    @Transactional
    public void release(String sku, int quantity) {
        stockRepository.findBySku(sku).ifPresent(s -> s.available += quantity);
    }

    void onStart(@Observes StartupEvent ev) {
        long skus = stockRepository.count();
        System.out.println("Inventory ready with " + skus + " SKUs");
    }

    @ConsumeEvent("inventory.restock")
    @Transactional
    public void restock(Stock incoming) {
        stockRepository.persist(incoming);
    }
}
