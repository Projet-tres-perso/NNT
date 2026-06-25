package com.example.smsnat

import retrofit2.Response
import retrofit2.http.Body
import retrofit2.http.POST

data class SmsInboundRequest(
    val from_msisdn: String,
    val to_msisdn: String,
    val message: String,
    val timestamp: String? = null
)

data class SmsInboundResponse(
    val success: Boolean,
    val device_id: String?,
    val clean_message: String,
    val nat_id: String?,
    val message: String
)

data class GatewayStatusResponse(
    val gateway_id: String,
    val version: String,
    val uptime_seconds: Long
)

data class HeartbeatRequest(
    val android_id: String,
    val host_ip: String,
    val port: Int,
    val battery_level: Int?
)

data class HeartbeatResponse(
    val success: Boolean,
    val message: String
)

interface GatewayService {
    @POST("/sms/inbound")
    suspend fun notifyInboundSms(@Body request: SmsInboundRequest): Response<SmsInboundResponse>

    @retrofit2.http.GET("/status")
    suspend fun getGatewayStatus(): Response<GatewayStatusResponse>

    @POST("/android/heartbeat")
    suspend fun sendHeartbeat(@Body request: HeartbeatRequest): Response<HeartbeatResponse>
}
