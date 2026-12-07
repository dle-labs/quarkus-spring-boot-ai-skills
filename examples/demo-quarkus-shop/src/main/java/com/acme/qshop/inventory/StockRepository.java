package com.acme.qshop.inventory;

import io.quarkus.hibernate.orm.panache.PanacheRepositoryBase;
import jakarta.enterprise.context.ApplicationScoped;
import java.util.Optional;

@ApplicationScoped
public class StockRepository implements PanacheRepositoryBase<Stock, String> {

    public Optional<Stock> findBySku(String sku) {
        return find("sku", sku).firstResultOptional();
    }
}
