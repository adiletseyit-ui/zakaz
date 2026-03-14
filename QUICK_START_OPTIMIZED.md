<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Agent Stream Debugger</title>
    <style>
        body { font-family: sans-serif; background: #222; color: #fff; display: flex; flex-direction: column; align-items: center; padding: 20px; }
        #screen { border: 2px solid #555; max-width: 90%; margin-bottom: 20px; }
        #logs { width: 90%; height: 200px; background: #111; border: 1px solid #444; padding: 10px; overflow-y: scroll; font-family: monospace; }
        .log-entry { margin-bottom: 5px; border-bottom: 1px solid #333; }
        .action { color: #4CAF50; }
        .perception { color: #2196F3; }
    </style>
</head>
<body>
    <h1>Agent Vision</h1>
    <img id="screen" src="" alt="Waiting for stream..." />
    <div id="logs"></div>

    <script>
        const ws = new WebSocket("ws://localhost:8000/ws");
        const screen = document.getElementById("screen");
        const logs = document.getElementById("logs");

        ws.onmessage = function(event) {
            const data = JSON.parse(event.data);
            
            if (data.type === "perception" || data.type === "action") {
                // In a real implementation, 'message' might contain the screenshot URL or base64
                // For now, our server.py sends text updates, we'd need to fetch the image separately
                // or have the WS send the image data.
                
                // Let's assume the server relies on us polling /perception or sends a base64 in 'image' field (not yet implemented in python)
                // For this demo, let's just log the text.
                log(data.type, data.message);
                
                // If the message contains a screenshot path (from browser_tools), we could reload
                // For now, let's just say "Image Updated"
            }
        };

        function log(type, msg) {
            const div = document.createElement("div");
            div.className = "log-entry " + type;
            div.innerText = `[${new Date().toLocaleTimeString()}] ${type.toUpperCase()}: ${msg}`;
            logs.insertBefore(div, logs.firstChild);
        }
    </script>
</body>
</html>
