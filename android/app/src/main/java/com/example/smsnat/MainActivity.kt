package com.example.smsnat

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Bundle
import android.view.View
import android.widget.AdapterView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.EditText
import android.widget.Spinner
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

class MainActivity : AppCompatActivity() {
    
    companion object {
        var appContext: Context? = null
        private const val REQUEST_CODE_PERMISSIONS = 123
    }

    private lateinit var statusText: TextView
    private lateinit var gatewayInput: EditText
    private var smsServer: SmsServer? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        appContext = applicationContext
        setContentView(R.layout.activity_main)

        checkPermissions()
        
        // Start the HTTP server
        smsServer = SmsServer(8081)
        smsServer?.start()
        
        // Initialize views
        statusText = findViewById(R.id.statusText)
        gatewayInput = findViewById(R.id.gatewayInput)
        val saveButton = findViewById<Button>(R.id.saveButton)

        statusText.text = getString(R.string.status_running)
        
        // Load preferences
        val prefs = getSharedPreferences("sms_nat_prefs", Context.MODE_PRIVATE)
        gatewayInput.setText(prefs.getString("gateway_url", "http://192.168.1.50:8080"))

        checkDefaultSmsApp()
        setupSimSpinner()

        saveButton.setOnClickListener {
            val url = gatewayInput.text.toString()
            if (url.isNotEmpty()) {
                // Save config
                prefs.edit().putString("gateway_url", url).apply()
                
                statusText.text = getString(R.string.status_connecting)
                statusText.setTextColor(ContextCompat.getColor(this, R.color.neon_cyan))
                saveButton.isEnabled = false

                // Test connection
                CoroutineScope(Dispatchers.IO).launch {
                    try {
                        val retrofit = Retrofit.Builder()
                            .baseUrl(url)
                            .addConverterFactory(GsonConverterFactory.create())
                            .build()
                        
                        val service = retrofit.create(GatewayService::class.java)
                        val response = service.getGatewayStatus()
                        
                        withContext(Dispatchers.Main) {
                            saveButton.isEnabled = true
                            if (response.isSuccessful) {
                                val cleanUrl = url.replace("http://", "")
                                statusText.text = getString(R.string.status_connected, cleanUrl)
                                statusText.setTextColor(ContextCompat.getColor(this@MainActivity, R.color.neon_cyan))
                                Toast.makeText(this@MainActivity, getString(R.string.toast_connected), Toast.LENGTH_SHORT).show()
                                
                                // Start Heartbeat Service
                                val intent = Intent(this@MainActivity, HeartbeatService::class.java)
                                ContextCompat.startForegroundService(this@MainActivity, intent)
                            } else {
                                statusText.text = getString(R.string.status_connection_failed, response.code())
                                statusText.setTextColor(ContextCompat.getColor(this@MainActivity, R.color.neon_magenta))
                            }
                        }
                    } catch (e: Exception) {
                        withContext(Dispatchers.Main) {
                            saveButton.isEnabled = true
                            statusText.text = getString(R.string.status_connection_error)
                            statusText.setTextColor(ContextCompat.getColor(this@MainActivity, R.color.neon_magenta))
                            Toast.makeText(this@MainActivity, getString(R.string.toast_error, e.message), Toast.LENGTH_LONG).show()
                        }
                    }
                }
            }
        }
    }

    private val connectionReceiver = object : android.content.BroadcastReceiver() {
        override fun onReceive(context: Context?, intent: Intent?) {
            if (intent?.action == "com.example.smsnat.CONNECTION_STATUS") {
                val isConnected = intent.getBooleanExtra("is_connected", false)
                updateConnectionStatus(isConnected)
            }
        }
    }

    override fun onResume() {
        super.onResume()
        val filter = android.content.IntentFilter("com.example.smsnat.CONNECTION_STATUS")
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.TIRAMISU) {
            registerReceiver(connectionReceiver, filter, Context.RECEIVER_NOT_EXPORTED)
        } else {
            registerReceiver(connectionReceiver, filter)
        }
    }

    override fun onPause() {
        super.onPause()
        unregisterReceiver(connectionReceiver)
    }

    private fun updateConnectionStatus(isConnected: Boolean) {
        val statusIndicator = findViewById<TextView>(R.id.statusText)
        if (isConnected) {
            statusIndicator.text = getString(R.string.status_connected, gatewayInput.text.toString().replace("http://", ""))
            statusIndicator.setTextColor(ContextCompat.getColor(this, R.color.neon_cyan))
        } else {
            statusIndicator.text = getString(R.string.status_connection_failed, 0) // Using 0 as generic error code
            statusIndicator.text = "DISCONNECTED - RETRYING..."
            statusIndicator.setTextColor(ContextCompat.getColor(this, R.color.neon_magenta))
        }
    }

    private fun setupSimSpinner() {
        val simSpinner = findViewById<Spinner>(R.id.simSpinner)
        val simList = SimHelper.getActiveSims(this)
        
        if (simList.isEmpty()) {
            simSpinner.visibility = View.GONE
            return
        }
        
        val adapter = ArrayAdapter(this, android.R.layout.simple_spinner_item, 
            simList.map { "${it.displayName} (${it.carrierName})" })
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item)
        simSpinner.adapter = adapter
        
        val prefs = getSharedPreferences("sms_nat_prefs", Context.MODE_PRIVATE)
        val savedSubId = prefs.getInt("preferred_sim_id", -1)
        
        // Restore selection
        val selectedIndex = simList.indexOfFirst { it.subscriptionId == savedSubId }
        if (selectedIndex != -1) {
            simSpinner.setSelection(selectedIndex)
        }
        
        simSpinner.onItemSelectedListener = object : AdapterView.OnItemSelectedListener {
             override fun onItemSelected(parent: AdapterView<*>, view: View?, position: Int, id: Long) {
                 val selectedSim = simList[position]
                 prefs.edit().putInt("preferred_sim_id", selectedSim.subscriptionId).apply()
                 Toast.makeText(this@MainActivity, getString(R.string.toast_sim_selected, selectedSim.displayName), Toast.LENGTH_SHORT).show()
             }
             override fun onNothingSelected(parent: AdapterView<*>) {}
        }
    }

    private fun checkDefaultSmsApp() {
        if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.KITKAT) {
            val defaultSmsPackage = android.provider.Telephony.Sms.getDefaultSmsPackage(this)
            if (defaultSmsPackage != packageName) {
                androidx.appcompat.app.AlertDialog.Builder(this)
                    .setTitle("Set as Default SMS App")
                    .setMessage("To ensure reliable background sending, this app must be the default SMS handler.\n\nPlease accept the prompt to change the default SMS app.")
                    .setPositiveButton("Set Default") { _, _ ->
                        val intent = Intent(android.provider.Telephony.Sms.Intents.ACTION_CHANGE_DEFAULT)
                        intent.putExtra(android.provider.Telephony.Sms.Intents.EXTRA_PACKAGE_NAME, packageName)
                        startActivity(intent)
                    }
                    .setNegativeButton("Cancel", null)
                    .show()
            }
        }
    }

    private fun checkPermissions() {
        val permissions = arrayOf(
            Manifest.permission.RECEIVE_SMS,
            Manifest.permission.SEND_SMS,
            Manifest.permission.READ_PHONE_STATE,
            Manifest.permission.ACCESS_WIFI_STATE,
            Manifest.permission.ACCESS_NETWORK_STATE
        )
        // Add FOREGROUND_SERVICE for Android P+
        val allPermissions = if (android.os.Build.VERSION.SDK_INT >= android.os.Build.VERSION_CODES.P) {
            permissions + Manifest.permission.FOREGROUND_SERVICE
        } else {
            permissions
        }
        
        val missingPermissions = allPermissions.filter {
            ContextCompat.checkSelfPermission(this, it) != PackageManager.PERMISSION_GRANTED
        }

        if (missingPermissions.isNotEmpty()) {
            showPermissionRationale(missingPermissions)
        }
    }
    
    private fun showPermissionRationale(missingPermissions: List<String>) {
        androidx.appcompat.app.AlertDialog.Builder(this)
            .setTitle(getString(R.string.permissions_title))
            .setMessage(getString(R.string.permissions_message))
            .setPositiveButton(getString(R.string.button_ok)) { _, _ ->
                ActivityCompat.requestPermissions(this, missingPermissions.toTypedArray(), REQUEST_CODE_PERMISSIONS)
            }
            .setNegativeButton(getString(R.string.button_exit)) { _, _ ->
                finish()
            }
            .setCancelable(false)
            .show()
    }
}
