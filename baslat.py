import webbrowser
from urllib.request import urlopen

url = "http://127.0.0.1:5051/giris"


def main():
    try:
        with urlopen(url, timeout=2) as page:
            if b"Kamp" not in page.read():
                raise RuntimeError("5051 numaralı bağlantı noktası kullanımda.")
    except OSError:
        from waitress import create_server

        from app import app

        server = create_server(app, host="127.0.0.1", port=5051)
        print(url, flush=True)
        webbrowser.open(url)
        server.run()
    else:
        webbrowser.open(url)


if __name__ == "__main__":
    main()
