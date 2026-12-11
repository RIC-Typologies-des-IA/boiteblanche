#!/usr/bin/env python3
"""
Micro-serveur HTTP pour tester generate_prenoms.html avec les headers COOP/COEP.


ipconfig getifaddr en0 sur mac pour @IP

http://10.0.0.158:8000 sur smartphone
"""

from http.server import SimpleHTTPRequestHandler
import socketserver
import os

# Force le répertoire de travail vers celui du script
os.chdir(os.path.dirname(os.path.abspath(__file__)))


def main():
    PORT = 8000
    Handler = SimpleHTTPRequestHandler

    print("=" * 60)
    print("🚀 Micro-serveur pour Web")
    print("=" * 60)
    print(f"📍 Serveur démarré sur: http://localhost:{PORT}")
    print(f"📄 Répertoire: {os.getcwd()}")
    print(f"📄 Accédez à: http://localhost:{PORT}/index.html")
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