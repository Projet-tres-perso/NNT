package com.example.smsnat

import android.telephony.SmsManager
import android.util.Log
import io.ktor.serialization.gson.*
import io.ktor.server.application.*
import io.ktor.server.engine.*
import io.ktor.server.netty.*
import io.ktor.server.plugins.contentnegotiation.*
import io.ktor.server.request.*
import io.ktor.server.response.*
import io.ktor.server.routing.*
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

data class AndroidSMSForwardRequest(
    val dest_msisdn: String,
    val message: String,
    val nat_id: String
)

class SmsServer(private val port: Int = 8081) {
    private val TAG = "SmsServer"
    private var server: NettyApplicationEngine? = null

    fun start() {
        if (server != null) return
        
        server = embeddedServer(Netty, port = port) {
            install(ContentNegotiation) {
                gson()
            }
            routing {
                get("/health") {
                    call.respond(mapOf("success" to true, "status" to "Android Gateway Active"))
                }
                
                post("/sms/send") {
                    try {
                        val request = call.receive<AndroidSMSForwardRequest>()
                        Log.d(TAG, "Request to send SMS: $request")
                        
                        val success = sendSms(request.dest_msisdn, request.message)
                        
                        call.respond(mapOf(
                            "success" to success,
                            "nat_id" to request.nat_id,
                            "message" to if (success) "SMS sent" else "Failed to send SMS"
                        ))
                    } catch (e: Exception) {
                        Log.e(TAG, "Error handling /sms/send", e)
                        call.respond(mapOf("success" to false, "message" to e.message))
                    }
                }
            }
        }.start(wait = false)
        
        Log.i(TAG, "Server started on port $port")
    }

    fun stop() {
        server?.stop(1000, 2000)
        server = null
        Log.i(TAG, "Server stopped")
    }

    private fun sendSms(phoneNumber: String, message: String): Boolean {
        // Use SimHelper which handles Multi-SIM logic
        // We need context here, but SmsServer is isolated.
        // Quick fix: pass context or use an Application singleton.
        // Creating a static context reference in MainActivity is risky but easy for PoC.
        return SimHelper.sendSms(MainActivity.appContext!!, phoneNumber, message)
    }
}
