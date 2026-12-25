package com.camaresh.handctrl

import android.Manifest
import android.content.pm.PackageManager
import android.graphics.Bitmap
import android.graphics.Matrix
import android.os.SystemClock
import android.util.Size
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import com.google.mediapipe.framework.image.BitmapImageBuilder
import com.google.mediapipe.tasks.core.BaseOptions
import com.google.mediapipe.tasks.core.Delegate
import com.google.mediapipe.tasks.vision.core.RunningMode
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult
import org.godotengine.godot.Godot
import org.godotengine.godot.plugin.GodotPlugin
import org.godotengine.godot.plugin.UsedByGodot
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.atomic.AtomicBoolean
import java.util.concurrent.atomic.AtomicReference

/**
 * Godot 4.6 Android plugin running MediaPipe Hand Landmarker (21 points x 2 hands)
 * on the front camera via CameraX LIVE_STREAM mode.
 *
 * All inference runs off the Godot render thread and publishes the latest snapshot
 * atomically as a compact JSON string polled via get_json().
 */
class HandCtrlPlugin(godot: Godot) : GodotPlugin(godot) {

    override fun getPluginName(): String = "HandCtrl"

    private val running = AtomicBoolean(false)
    private val latestJson = AtomicReference(
        """{"ok":false,"err":"stopped","fps":0.0,"hands":[]}"""
    )

    private var cameraProvider: ProcessCameraProvider? = null
    private var handLandmarker: HandLandmarker? = null
    private var executor: ExecutorService? = null
    private var lastFrameMs: Long = 0L
    private var emaFps: Float = 0.0f

    companion object {
        private const val REQ_CAMERA = 4602
        private const val MODEL_ASSET = "hand_landmarker.task"
    }

    @UsedByGodot
    fun has_permission(): Boolean {
        val act = activity ?: return false
        return ContextCompat.checkSelfPermission(act, Manifest.permission.CAMERA) ==
            PackageManager.PERMISSION_GRANTED
    }

    @UsedByGodot
    fun request_permission() {
        val act = activity ?: return
        runOnUiThread {
            ActivityCompat.requestPermissions(act, arrayOf(Manifest.permission.CAMERA), REQ_CAMERA)
        }
    }

    @UsedByGodot
    fun is_running(): Boolean = running.get()

    @UsedByGodot
    fun get_json(): String = latestJson.get()

    @UsedByGodot
    fun start(): Boolean {
        if (running.get()) return true
        val act = activity ?: run {
            latestJson.set("""{"ok":false,"err":"no_activity","fps":0.0,"hands":[]}""")
            return false
        }
        if (!has_permission()) {
            request_permission()
            latestJson.set("""{"ok":false,"err":"no_permission","fps":0.0,"hands":[]}""")
            return false
        }

        if (executor == null || executor!!.isShutdown) {
            executor = Executors.newSingleThreadExecutor()
        }

        try {
            handLandmarker = buildLandmarker(Delegate.GPU) ?: buildLandmarker(Delegate.CPU)
        } catch (e: Exception) {
            latestJson.set("""{"ok":false,"err":"model_err:${safe(e.message)}","fps":0.0,"hands":[]}""")
            return false
        }

        val fut = ProcessCameraProvider.getInstance(act)
        fut.addListener({
            try {
                val provider = fut.get()
                cameraProvider = provider
                val analysis = ImageAnalysis.Builder()
                    .setTargetResolution(Size(640, 480))
                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                    .setOutputImageFormat(ImageAnalysis.OUTPUT_IMAGE_FORMAT_RGBA_8888)
                    .build()

                analysis.setAnalyzer(executor!!) { proxy ->
                    analyzeFrame(proxy)
                }

                provider.unbindAll()
                val owner = act as? LifecycleOwner ?: run {
                    latestJson.set("""{"ok":false,"err":"no_lifecycle","fps":0.0,"hands":[]}""")
                    return@addListener
                }
                provider.bindToLifecycle(owner, CameraSelector.DEFAULT_FRONT_CAMERA, analysis)
                running.set(true)
                latestJson.set("""{"ok":true,"err":"","fps":0.0,"hands":[]}""")
            } catch (e: Exception) {
                latestJson.set("""{"ok":false,"err":"cam_err:${safe(e.message)}","fps":0.0,"hands":[]}""")
                running.set(false)
            }
        }, ContextCompat.getMainExecutor(act))

        return true
    }

    @UsedByGodot
    fun stop() {
        running.set(false)
        val act = activity
        if (act != null) {
            runOnUiThread {
                try {
                    cameraProvider?.unbindAll()
                } catch (_: Exception) {
                }
                cameraProvider = null
            }
        }
        try {
            handLandmarker?.close()
        } catch (_: Exception) {
        }
        handLandmarker = null
        executor?.shutdownNow()
        executor = null
        latestJson.set("""{"ok":false,"err":"stopped","fps":0.0,"hands":[]}""")
    }

    override fun onMainDestroy() {
        stop()
        super.onMainDestroy()
    }

    private fun buildLandmarker(delegate: Delegate): HandLandmarker? {
        val act = activity ?: return null
        return try {
            val base = BaseOptions.builder()
                .setModelAssetPath(MODEL_ASSET)
                .setDelegate(delegate)
                .build()
            val opts = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(base)
                .setRunningMode(RunningMode.LIVE_STREAM)
                .setNumHands(2)
                .setMinHandDetectionConfidence(0.55f)
                .setMinHandPresenceConfidence(0.50f)
                .setMinTrackingConfidence(0.50f)
                .setResultListener { res, _ -> publishResult(res) }
                .setErrorListener { err ->
                    latestJson.set("""{"ok":false,"err":"mp:${safe(err.message)}","fps":0.0,"hands":[]}""")
                }
                .build()
            HandLandmarker.createFromOptions(act, opts)
        } catch (_: Exception) {
            null
        }
    }

    private fun analyzeFrame(proxy: ImageProxy) {
        val lm = handLandmarker
        if (!running.get() || lm == null) {
            proxy.close()
            return
        }
        try {
            val w = proxy.width
            val h = proxy.height
            val raw = Bitmap.createBitmap(w, h, Bitmap.Config.ARGB_8888)
            raw.copyPixelsFromBuffer(proxy.planes[0].buffer)

            // Rotate to display upright & mirror horizontally for front camera feel.
            val rotDeg = proxy.imageInfo.rotationDegrees.toFloat()
            val mtx = Matrix().apply {
                if (rotDeg != 0f) postRotate(rotDeg)
                postScale(-1f, 1f, w * 0.5f, h * 0.5f)
            }
            val bmp = Bitmap.createBitmap(raw, 0, 0, raw.width, raw.height, mtx, true)
            if (bmp !== raw) raw.recycle()

            val mpImg = BitmapImageBuilder(bmp).build()
            val ts = SystemClock.uptimeMillis()
            lm.detectAsync(mpImg, ts)
        } catch (e: Exception) {
            latestJson.set("""{"ok":false,"err":"frame:${safe(e.message)}","fps":0.0,"hands":[]}""")
        } finally {
            proxy.close()
        }
    }

    private fun publishResult(res: HandLandmarkerResult) {
        val now = SystemClock.uptimeMillis()
        if (lastFrameMs > 0L) {
            val dt = (now - lastFrameMs).coerceAtLeast(1L)
            val inst = 1000.0f / dt.toFloat()
            emaFps = if (emaFps <= 0.0f) inst else (emaFps * 0.8f + inst * 0.2f)
        }
        lastFrameMs = now

        val sb = StringBuilder(2048)
        sb.append("""{"ok":true,"err":"","fps":""").append(String.format("%.1f", emaFps)).append(""","hands":[""")

        val hands = res.landmarks()
        val handed = res.handednesses()
        for (i in hands.indices) {
            if (i > 0) sb.append(',')
            val sideRaw = if (i < handed.size && handed[i].isNotEmpty()) {
                handed[i][0].categoryName()
            } else {
                if (i == 0) "Left" else "Right"
            }
            // Input bitmap is mirrored so MediaPipe's label matches the player's own left/right hand.
            sb.append("""{"side":""").append(sideRaw).append("""","lm":[""")
            val pts = hands[i]
            for (j in pts.indices) {
                if (j > 0) sb.append(',')
                val p = pts[j]
                sb.append('[')
                    .append(String.format("%.4f", p.x())).append(',')
                    .append(String.format("%.4f", p.y())).append(',')
                    .append(String.format("%.4f", p.z())).append(']')
            }
            sb.append("]}")
        }
        sb.append("]}")
        latestJson.set(sb.toString())
    }

    private fun safe(s: String?): String = (s ?: "unknown").replace("\"", "'").replace("\n", " ").take(80)
}
