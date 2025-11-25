import socket
import os
import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox
import threading 

# ------------------------------
# FUNCIONES DEL CLIENTE 
# ------------------------------

def recv_line(sock):
    data = b""
    while not data.endswith(b"\n"):
        parte = sock.recv(1)
        if not parte:
            break
        data += parte
    return data.decode().strip()


def enviar_archivo(sock, nombre, log):
    if not os.path.exists(nombre):
        log("El archivo no existe.")
        return

    sock.sendall(b"SEND\n")
    resp = recv_line(sock)
    if resp != "OK":
        log(f"Servidor rechazó el envío: {resp}") 
        return

    sock.sendall((os.path.basename(nombre) + "\n").encode()) 
    resp = recv_line(sock)
    if resp != "OK":
        log(f"Servidor no aceptó nombre: {resp}")
        return

    tamaño = os.path.getsize(nombre)
    sock.sendall((str(tamaño) + "\n").encode())

    resp = recv_line(sock)
    if resp != "OK":
        log(f"Servidor no aceptó tamaño: {resp}")
        return

    with open(nombre, "rb") as f:
        while True:
            bloque = f.read(4096)
            if not bloque:
                break
            sock.sendall(bloque)

    fin = recv_line(sock)
    if fin == "DONE":
        log("Archivo enviado correctamente.")
    else:
        log(f"Error: no se recibió confirmación final, se recibió '{fin}'.") 
    return fin == "DONE" # Devolver si fue exitoso o no


def recibir_archivo(sock, nombre, log):

    resp = recv_line(sock) 

    if resp == "NOFILE":
        log("El archivo no existe en el servidor.")
        return False

    if not resp.isdigit():
        log(f"Tamaño inválido recibido: '{resp}'.")
        return False

    tamaño = int(resp)
    os.makedirs("recibidos", exist_ok=True)
    ruta = os.path.join("recibidos", nombre)

    with open(ruta, "wb") as f:
        recibido = 0
        while recibido < tamaño:
            data = sock.recv(min(4096, tamaño - recibido))
            if not data:
                break # Conexión cerrada inesperadamente
            f.write(data)
            recibido += len(data)

    
    if recibido < tamaño:
        log(f"Advertencia: Se recibió solo {recibido} de {tamaño} bytes.")
        return False

    fin = recv_line(sock)
    if fin == "DONE":
        log(f"Archivo recibido correctamente: {ruta}")
    else:
        log(f"Error: no se recibió confirmación final, se recibió '{fin}'.")
    return fin == "DONE"


# ------------------------------
# INTERFAZ TKINTER
# ------------------------------

class ClienteGUI:
    def __init__(self, root):
        self.root = root 
        self.sock = None
        self.is_connected = False 

        root.title("Cliente Socket")
        root.geometry("600x450")

        tk.Label(root, text="IP:").place(x=10, y=10)
        self.ip_entry = tk.Entry(root)
        self.ip_entry.insert(0, "127.0.0.1") #Aqui ponga su ip profe.
        self.ip_entry.place(x=60, y=10)

        tk.Label(root, text="Puerto:").place(x=250, y=10)
        self.port_entry = tk.Entry(root, width=6)
        self.port_entry.insert(0, "5000")
        self.port_entry.place(x=310, y=10)

        self.connect_button = tk.Button(root, text="Conectar", command=self.iniciar_conexion)
        self.connect_button.place(x=400, y=6)
        
        self.disconnect_button = tk.Button(root, text="Desconectar", command=self.desconectar, state=tk.DISABLED)
        self.disconnect_button.place(x=400, y=35)


        # Botón para enviar archivo
        self.send_button = tk.Button(root, text="Enviar archivo", command=self.iniciar_envio_archivo, state=tk.DISABLED)
        self.send_button.place(x=10, y=50)

        # Descargar archivo
        tk.Label(root, text="Archivo a descargar:").place(x=10, y=100)
        self.get_entry = tk.Entry(root, width=30)
        self.get_entry.place(x=150, y=100)
        self.get_button = tk.Button(root, text="Descargar", command=self.iniciar_descarga_archivo, state=tk.DISABLED)
        self.get_button.place(x=400, y=95)

        # Cuadro de logs
        self.log_box = scrolledtext.ScrolledText(root, width=70, height=15)
        self.log_box.place(x=10, y=150)
        
        # Manejo del cierre de la ventana
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    # --------------------------
    # Funciones de GUI y Threading
    # --------------------------

    def log(self, msg):

        self.log_box.after(0, lambda: self.log_box.insert(tk.END, msg + "\n"))
        self.log_box.after(0, lambda: self.log_box.see(tk.END))

    def iniciar_conexion(self):
        if self.is_connected:
            messagebox.showwarning("Advertencia", "Ya estás conectado.")
            return
        
        # Deshabilita el botón mientras se conecta
        self.connect_button.config(state=tk.DISABLED)
        self.log("Intentando conectar...")
        thread = threading.Thread(target=self._conectar_thread)
        thread.start()

    def _conectar_thread(self):
        ip = self.ip_entry.get()
        port = int(self.port_entry.get())

        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.settimeout(5) 
            self.sock.connect((ip, port))
            self.sock.settimeout(None) 
            self.is_connected = True
            self.log(f"Conectado al servidor {ip}:{port}")
            self.root.after(0, self.actualizar_estado_botones)
        except socket.timeout:
            self.log("Error de conexión: Tiempo de espera agotado.")
            messagebox.showerror("Error", "Error de conexión: El servidor no responde o la IP/Puerto es incorrecta (Timeout).")
        except ConnectionRefusedError:
            self.log("Error de conexión: Conexión rechazada.")
            messagebox.showerror("Error", "Error de conexión: El servidor rechazó la conexión. Asegúrate de que esté funcionando.")
        except Exception as e:
            self.log(f"Error de conexión: {e}")
            messagebox.showerror("Error", str(e))
        finally:
            # Vuelve a habilitar el botón de conectar si la conexión falló
            if not self.is_connected:
                self.root.after(0, self.connect_button.config, {'state': tk.NORMAL})

    def desconectar(self):
        if self.sock:
            try:
                self.sock.sendall(b"EXIT\n")
                self.sock.shutdown(socket.SHUT_RDWR)
                self.sock.close()
                self.sock = None
                self.is_connected = False
                self.log("Desconectado del servidor.")
            except Exception as e:
                self.log(f"Error al desconectar: {e}")
            finally:
                self.actualizar_estado_botones()

    def actualizar_estado_botones(self):
        if self.is_connected:
            self.connect_button.config(state=tk.DISABLED)
            self.disconnect_button.config(state=tk.NORMAL)
            self.send_button.config(state=tk.NORMAL)
            self.get_button.config(state=tk.NORMAL)
        else:
            self.connect_button.config(state=tk.NORMAL)
            self.disconnect_button.config(state=tk.DISABLED)
            self.send_button.config(state=tk.DISABLED)
            self.get_button.config(state=tk.DISABLED)


    def iniciar_envio_archivo(self):
        if not self.is_connected:
            messagebox.showwarning("Advertencia", "Primero debes conectarte.")
            return

        nombre = filedialog.askopenfilename()
        if nombre:
            self.log(f"Preparando para enviar archivo: {nombre}")         
            self.send_button.config(state=tk.DISABLED)
            self.get_button.config(state=tk.DISABLED)
            thread = threading.Thread(target=self._enviar_archivo_thread, args=(nombre,))
            thread.start()

    def _enviar_archivo_thread(self, nombre_archivo):
        try:
            enviar_archivo(self.sock, nombre_archivo, self.log)
        except Exception as e:
            self.log(f"Error durante el envío: {e}")
            messagebox.showerror("Error de envío", str(e))
        finally:
            self.root.after(0, self.actualizar_estado_botones)


    def iniciar_descarga_archivo(self):
        if not self.is_connected:
            messagebox.showwarning("Advertencia", "Primero debes conectarte.")
            return

        nombre = self.get_entry.get()
        if not nombre:
            messagebox.showwarning("Advertencia", "Ingresa un nombre de archivo.")
            return

        self.log(f"Preparando para descargar archivo: {nombre}")
        self.send_button.config(state=tk.DISABLED)
        self.get_button.config(state=tk.DISABLED)
        thread = threading.Thread(target=self._descargar_archivo_thread, args=(nombre,))
        thread.start()

    def _descargar_archivo_thread(self, nombre_archivo):
        try:
            self.sock.sendall(f"GET {nombre_archivo}\n".encode())
            recibir_archivo(self.sock, nombre_archivo, self.log)
        except Exception as e:
            self.log(f"Error durante la descarga: {e}")
            messagebox.showerror("Error de descarga", str(e))
        finally:
            self.root.after(0, self.actualizar_estado_botones)
            
    def on_closing(self):
        if self.is_connected:
            self.desconectar() 
        self.root.destroy()


# ------------------------------
# MAIN
# ------------------------------

if __name__ == "__main__":
    root = tk.Tk()
    app = ClienteGUI(root)
    root.mainloop()