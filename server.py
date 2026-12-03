#!/usr/bin/env python3
"""
Micro-serveur HTTP pour tester generate_prenoms.html avec les headers COOP/COEP.
"""

from http.server import SimpleHTTPRequestHandler
import socketserver
import os

# Force le répertoire de travail vers celui du script
os.chdir(os.path.dirname(os.path.abspath(__file__)))

class ONNXHandler(SimpleHTTPRequestHandler):
    """Handler qui ajoute les headers COOP/COEP pour le multithreading WASM."""

    def end_headers(self):
        self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
        self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        super().end_headers()

    def do_GET(self):
        """Serve les fichiers du dossier courant."""
        """         if self.path == '/' or self.path == '/index.html':
            self.path = '/generate_prenoms.html' """
        return super().do_GET()

def main():
    PORT = 8000
    Handler = ONNXHandler

    print("=" * 60)
    print("🚀 Micro-serveur pour ONNX Runtime Web")
    print("=" * 60)
    print(f"📍 Serveur démarré sur: http://localhost:{PORT}")
    print(f"📄 Répertoire: {os.getcwd()}")
    print(f"📄 Accédez à: http://localhost:{PORT}/generate_prenoms.html")
    print("=" * 60)
    print("⌨️  Appuyez sur Ctrl+C pour arrêter le serveur")
    print("=" * 60)

    with socketserver.TCPServer(("", PORT), Handler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n🛑 Serveur arrêté.")

if __name__ == "__main__":
    main()