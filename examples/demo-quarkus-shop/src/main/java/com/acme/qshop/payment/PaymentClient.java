package com.acme.qshop.payment;

import jakarta.ws.rs.POST;
import jakarta.ws.rs.Path;
import org.eclipse.microprofile.rest.client.inject.RegisterRestClient;

/** Calls the external payment provider. */
@RegisterRestClient(configKey = "payment-api")
@Path("/v1/payments")
public interface PaymentClient {

    @POST
    void charge(PaymentRequest request);
}
