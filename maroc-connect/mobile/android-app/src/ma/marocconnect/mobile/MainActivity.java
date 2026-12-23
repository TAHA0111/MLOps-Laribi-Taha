package ma.marocconnect.mobile;

import android.app.Activity;
import android.content.pm.ApplicationInfo;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URI;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.Set;

public final class MainActivity extends Activity {
    private static final String APP_HOST = "mobile.marocconnect.local";
    private static final String APP_URL = "https://" + APP_HOST + "/index.html";
    private WebView web;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(0xff142e38);
        getWindow().setNavigationBarColor(0xffffffff);
        web = new WebView(this);
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web.setBackgroundColor(0xff142e38);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.addJavascriptInterface(new ForecastBridge(), "MarocConnectNative");

        web.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                // The bridge is available only to the packaged application origin.
                return !"https".equals(request.getUrl().getScheme())
                    || !APP_HOST.equals(request.getUrl().getHost());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (!"https".equals(request.getUrl().getScheme())
                    || !APP_HOST.equals(request.getUrl().getHost())) {
                    return denied(403, "Forbidden");
                }
                String path = request.getUrl().getPath();
                if (path == null || path.equals("/")) path = "/index.html";
                if (path.contains("..") || path.contains("\\") || !path.startsWith("/")) {
                    return denied(400, "Bad Request");
                }
                try {
                    InputStream file = getAssets().open("web" + path);
                    String mime = path.endsWith(".js") ? "application/javascript"
                        : path.endsWith(".json") ? "application/json"
                        : path.endsWith(".css") ? "text/css"
                        : path.endsWith(".png") ? "image/png"
                        : path.endsWith(".ico") ? "image/x-icon" : "text/html";
                    return new WebResourceResponse(mime, "UTF-8", file);
                } catch (Exception error) {
                    android.util.Log.e("MarocConnect", "Packaged resource missing: " + path, error);
                    return denied(404, "Not Found");
                }
            }
        });
        setContentView(web);
        web.loadUrl(APP_URL);
    }

    private static WebResourceResponse denied(int code, String message) {
        return new WebResourceResponse("text/plain", "UTF-8", code, message,
            Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
    }

    private static final class ForecastBridge {
        private static final Set<String> PATHS = new HashSet<>(Arrays.asList(
            "/v1/model-info", "/v1/history", "/v1/predict"));
        private static final Set<String> LOCAL_HOSTS = new HashSet<>(Arrays.asList(
            "127.0.0.1", "localhost", "10.0.2.2"));

        @JavascriptInterface
        public String request(String base, String accessKey, String path, String body) {
            HttpURLConnection connection = null;
            try {
                URI uri = new URI(base);
                boolean local = LOCAL_HOSTS.contains(uri.getHost());
                if (!PATHS.contains(path) || uri.getUserInfo() != null
                    || uri.getQuery() != null || uri.getFragment() != null
                    || (uri.getPath() != null && !uri.getPath().isEmpty() && !"/".equals(uri.getPath()))
                    || !("https".equals(uri.getScheme()) || (local && "http".equals(uri.getScheme())))) {
                    throw new IllegalArgumentException("Adresse du service invalide.");
                }
                if (accessKey == null || accessKey.isEmpty() || accessKey.length() > 512
                    || accessKey.contains("\r") || accessKey.contains("\n")) {
                    throw new IllegalArgumentException("Clé d'accès invalide.");
                }
                if (body == null || body.length() > 1024) {
                    throw new IllegalArgumentException("Demande invalide.");
                }
                connection = (HttpURLConnection) new URL(base + path).openConnection();
                connection.setConnectTimeout(5500);
                connection.setReadTimeout(5500);
                connection.setInstanceFollowRedirects(false);
                connection.setRequestProperty("X-API-Key", accessKey);
                connection.setRequestProperty("Accept", "application/json");
                if (path.equals("/v1/predict")) {
                    connection.setRequestMethod("POST");
                    connection.setRequestProperty("Content-Type", "application/json");
                    connection.setDoOutput(true);
                    try (OutputStream output = connection.getOutputStream()) {
                        output.write(body.getBytes(StandardCharsets.UTF_8));
                    }
                } else {
                    connection.setRequestMethod("GET");
                }
                int status = connection.getResponseCode();
                InputStream stream = status >= 400 ? connection.getErrorStream() : connection.getInputStream();
                String response = "";
                if (stream != null) {
                    try (InputStream input = stream; ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {
                        byte[] buffer = new byte[4096];
                        int count;
                        while ((count = input.read(buffer)) != -1) {
                            if (bytes.size() + count > 262144) {
                                throw new IllegalArgumentException("Réponse du service trop volumineuse.");
                            }
                            bytes.write(buffer, 0, count);
                        }
                        response = bytes.toString("UTF-8");
                    }
                }
                return new JSONObject().put("status", status).put("body", response).toString();
            } catch (Exception error) {
                // No keys, credentials or remote response details are written to logs.
                String message = error instanceof IllegalArgumentException
                    ? error.getMessage() : "Connexion impossible. Vérifiez le service et son adresse.";
                try {
                    return new JSONObject().put("error", message).toString();
                } catch (Exception ignored) {
                    return "{\"error\":\"Connexion impossible.\"}";
                }
            } finally {
                if (connection != null) connection.disconnect();
            }
        }
    }

    @Override protected void onDestroy() {
        if (web != null) {
            web.removeJavascriptInterface("MarocConnectNative");
            web.stopLoading();
            web.destroy();
        }
        super.onDestroy();
    }
}

