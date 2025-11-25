import socket
import os

def recv_line(conn):
    data = b""
    while not data.endswith(b"\n"):
        parte = conn.recv(1)
        if not parte:
            break
        data += parte
    return data.decode().strip()

def recibir_archivo(conn):
    nombre = recv_line(conn)
    conn.sendall(b"OK\n") # hola profe.

    tamaño_raw = recv_line(conn)

    if not tamaño_raw.isdigit():
        print("ERROR tamaño inválido:", tamaño_raw)
        return

    tamaño = int(tamaño_raw)
    conn.sendall(b"OK\n") # recuerde cambiar la ip en el cliente.

    os.makedirs("recibidos", exist_ok=True)
    ruta = os.path.join("recibidos", nombre)

    with open(ruta, "wb") as f:
        recibido = 0
        while recibido < tamaño:
            datos = conn.recv(min(4096, tamaño - recibido))
            if not datos:
                break
            f.write(datos)
            recibido += len(datos)

    print(f"✔ Archivo recibido: {ruta}")
    conn.sendall(b"DONE\n")

def enviar_archivo(conn, nombre):
    if not os.path.exists(nombre):
        conn.sendall(b"NOFILE\n")
        print("✖ No existe:", nombre)
        return

    tamaño = os.path.getsize(nombre)
    conn.sendall(f"{tamaño}\n".encode())

    with open(nombre, "rb") as f:
        while True:
            bloque = f.read(4096)
            if not bloque:
                break
            conn.sendall(bloque)

    conn.sendall(b"DONE\n")
    print(f"✔ Enviado al cliente: {nombre}")

def server_program():
    host = "0.0.0.0"
    port = 5000

    server_socket = socket.socket()
    server_socket.bind((host, port))
    server_socket.listen(1)

    print(f"Servidor esperando conexiones en {host}:{port} ...")

    conn, address = server_socket.accept()
    print("📡 Cliente conectado:", address)

    while True:
        try: 
            comando = recv_line(conn).strip()

            if not comando:
                print("🔌 Cliente desconectado (comando vacío).")
                break

            if comando.upper() == "SEND":
                conn.sendall(b"OK\n") 
                recibir_archivo(conn)

            elif comando.upper().startswith("GET "):
                conn.sendall(b"OK\n") 
                nombre = comando[4:].strip()
                enviar_archivo(conn, nombre)

            elif comando.upper() == "EXIT":
                print("🔌 Cliente desconectado por comando 'EXIT'.")
                conn.close()
                break

            else:
                print("Comando desconocido:", repr(comando))
                conn.sendall(b"UNKNOWN_COMMAND\n") 

        except ConnectionResetError:
            print("❌ Cliente desconectado inesperadamente.")
            break
        except Exception as e:
            print(f"⚠️ Error en el bucle principal del servidor: {e}")
            break

    conn.close()
    print("Servidor cerrando conexión con el cliente.")


if __name__ == "__main__":
    server_program()