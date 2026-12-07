package com.acme.qshop.inventory;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class Stock {
    @Id
    public String sku;
    public int available;
}
