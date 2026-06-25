package com.example.smsnat

import android.app.Activity
import android.os.Bundle

class ComposeSmsActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // This activity is required to be the default SMS app, but we don't need a UI for composing.
        // We can just finish immediately or redirect to MainActivity.
        finish()
    }
}
