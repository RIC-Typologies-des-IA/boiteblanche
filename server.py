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

class MyHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        # Supprime le header If-Modified-Since pour éviter les réponses 304 Not Modified
        if 'If-Modified-Since' in self.headers:
            del self.headers['If-Modified-Since']
        # Laisse la méthode parente gérer le reste
        super().do_GET()

    def end_headers(self):
        # Ajoute les headers anti-cache
        self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate, max-age=0')
        self.send_header('Pragma', 'no-cache')
        self.send_header('Expires', '0')
        super().end_headers()

def main():
    PORT = 8000

    # Messages d'information (s'affichent au démarrage)
    print("=" * 60)
    print("🚀 Micro-serveur pour Web")
    print("=" * 60)
    print(f"📍 Serveur démarré sur: http://localhost:{PORT}")
    print(f"📄 Répertoire: {os.getcwd()}")
    print(f"📄 Accédez à: http://localhost:{PORT}/index.html")
    print("=" * 60)
    print("⌨️  Appuyez sur Ctrl+C pour arrêter le serveur")
    print("=" * 60)

    # Démarrage du serveur
    with socketserver.TCPServer(("", PORT), MyHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n\n🛑 Serveur arrêté.")

if __name__ == "__main__":
    main()