import socket
import threading
import time
import json
from datetime import datetime
import queue

# --- 全局配置 ---
NODE_NAME = socket.gethostname()
RACE_SERVER_PORT = 5003  # 竞速服务端口
DIRECTORY_SERVER_PORT = 5001  # 目录服务器端口
ELECTION_BROADCAST_PORT = 5002  # 选举广播端口
NODE_TIMEOUT = 15  # 节点超时时间
ELECTION_TIMEOUT = 3  # 选举超时时间(秒)
HEARTBEAT_INTERVAL = 5  # 心跳间隔(秒)

# --- 全局变量 ---
LOCAL_IP = None
is_directory_server = False
directory_server_ip = None
election_lock = threading.Lock()
online_nodes = {}
race_clients = {}
race_queue = queue.Queue(maxsize=100)

# --- 工具函数 ---
def get_local_ip():
    """获取本地IP地址"""
    s = None
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        if s:
            s.close()
    return ip

LOCAL_IP = get_local_ip()

# --- 自动化选举模块 ---
def elect_directory_server():
    """选举目录服务器"""
    global is_directory_server, directory_server_ip
    with election_lock:
        # 步骤1: 发送UDP广播，寻找现有目录服务器
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)
        found_server = None

        try:
            # 发送选举请求
            request_msg = json.dumps({"type": "election_request", "node_ip": LOCAL_IP}).encode('utf-8')
            for _ in range(3):  # 发送3次确保被收到
                sock.sendto(request_msg, ('<broadcast>', ELECTION_BROADCAST_PORT))
                time.sleep(0.5)

            # 等待响应
            start_time = time.time()
            while time.time() - start_time < ELECTION_TIMEOUT:
                try:
                    data, addr = sock.recvfrom(1024)
                    resp = json.loads(data.decode('utf-8'))
                    if resp.get("type") == "directory_server_response":
                        # 发现现有目录服务器
                        found_server = resp["server_ip"]
                        break
                except socket.timeout:
                    continue
        finally:
            sock.close()

        # 步骤2: 处理选举结果
        if found_server:
            # 找到现有目录服务器，自己作为普通节点
            is_directory_server = False
            directory_server_ip = found_server
            print(f"✅ 发现目录服务器: {directory_server_ip}")
            return

        # 步骤3: 未找到现有服务器，自己竞选目录服务器
        time.sleep(1)  # 等待其他节点的广播
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1.0)
        potential_servers = [LOCAL_IP]

        try:
            # 发送竞选声明
            announce_msg = json.dumps({"type": "election_announce", "node_ip": LOCAL_IP}).encode('utf-8')
            sock.sendto(announce_msg, ('<broadcast>', ELECTION_BROADCAST_PORT))

            # 收集其他竞选者
            start_time = time.time()
            while time.time() - start_time < 1:
                try:
                    data, addr = sock.recvfrom(1024)
                    resp = json.loads(data.decode('utf-8'))
                    if resp.get("type") == "election_announce" and resp["node_ip"] != LOCAL_IP:
                        potential_servers.append(resp["node_ip"])
                except socket.timeout:
                    continue
        finally:
            sock.close()

        # 步骤4: 从竞选者中选出目录服务器（IP最小的获胜）
        potential_servers.sort()
        elected_server = potential_servers[0]
        if elected_server == LOCAL_IP:
            # 自己当选目录服务器
            is_directory_server = True
            directory_server_ip = LOCAL_IP
            print(f"🎉 本机当选目录服务器 (IP: {LOCAL_IP})")
        else:
            # 其他节点当选
            is_directory_server = False
            directory_server_ip = elected_server
            print(f"✅ 选举完成，目录服务器: {directory_server_ip}")

# --- 选举响应监听 ---
def listen_for_election():
    """监听选举请求和声明"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        sock.bind(('', ELECTION_BROADCAST_PORT))
        sock.settimeout(1.0)
        while True:
            try:
                data, addr = sock.recvfrom(1024)
                msg = json.loads(data.decode('utf-8'))
                
                if msg.get("type") == "election_request":
                    # 收到选举请求，若自己是目录服务器则响应
                    if is_directory_server:
                        resp_msg = json.dumps({
                            "type": "directory_server_response",
                            "server_ip": LOCAL_IP
                        }).encode('utf-8')
                        sock.sendto(resp_msg, addr)
                
                elif msg.get("type") == "election_announce" and msg["node_ip"] != LOCAL_IP:
                    # 收到其他节点的竞选声明，无需处理
                    pass
            except socket.timeout:
                continue
            except Exception as e:
                print(f"选举监听错误: {e}")
                break
    finally:
        sock.close()

# --- 目录服务器HTTP服务 ---
def run_directory_server():
    """运行目录服务器HTTP服务"""
    from http.server import HTTPServer, BaseHTTPRequestHandler
    import json
    
    class DirectoryServerHandler(BaseHTTPRequestHandler):
        def do_POST(self):
            if self.path == '/api/register':
                # 注册节点
                content_length = int(self.headers['Content-Length'])
                post_data = self.rfile.read(content_length)
                data = json.loads(post_data.decode('utf-8'))
                
                node_id = f"{data['ip']}:{data['port']}"
                online_nodes[node_id] = {
                    "name": data.get("name", node_id),
                    "ip": data["ip"],
                    "port": data["port"],
                    "last_seen": datetime.timestamp(datetime.now())
                }
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok"}).encode('utf-8'))
            else:
                self.send_response(404)
                self.end_headers()
        
        def do_GET(self):
            if self.path == '/api/nodes':
                # 获取在线节点列表
                now = datetime.timestamp(datetime.now())
                to_remove = [n for n, info in online_nodes.items() if (now - info["last_seen"]) > NODE_TIMEOUT]
                for n in to_remove:
                    del online_nodes[n]
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                nodes_list = [{"id": k, "name": v["name"], "ip": v["ip"], "port": v["port"]} for k, v in online_nodes.items()]
                self.wfile.write(json.dumps({"nodes": nodes_list}).encode('utf-8'))
            else:
                self.send_response(404)
                self.end_headers()
        
        def log_message(self, format, *args):
            # 禁用默认日志
            return
    
    if is_directory_server:
        server = HTTPServer(('', DIRECTORY_SERVER_PORT), DirectoryServerHandler)
        print(f"📡 目录服务器运行在端口 {DIRECTORY_SERVER_PORT}")
        server.serve_forever()

# --- 节点管理器 ---
def node_manager_task(gui_queue):
    """节点管理任务，负责心跳和节点发现"""
    import requests
    while True:
        try:
            # 检查目录服务器可用性
            if not check_directory_server():
                print(f"⚠️  目录服务器连接失败，重新选举...")
                elect_directory_server()
                gui_queue.put({
                    "type": "log", 
                    "message": f"📡 目录服务器切换至: {directory_server_ip}"
                })

            # 向目录服务器发送心跳/注册
            try:
                requests.post(
                    f"http://{directory_server_ip}:{DIRECTORY_SERVER_PORT}/api/register",
                    json={"name": NODE_NAME, "ip": LOCAL_IP, "port": RACE_SERVER_PORT},
                    timeout=3
                )
            except Exception as e:
                print(f"⚠️  心跳失败: {str(e)}")
                gui_queue.put({
                    "type": "log", 
                    "message": f"❌ 与目录服务器通信失败: {directory_server_ip}"
                })
                time.sleep(2)
                continue

            # 获取在线节点列表
            try:
                resp = requests.get(
                    f"http://{directory_server_ip}:{DIRECTORY_SERVER_PORT}/api/nodes",
                    timeout=3
                )
                resp.raise_for_status()
                nodes = resp.json().get("nodes", [])
                # 更新GUI节点列表
                gui_queue.put({
                    "type": "update_nodes", 
                    "nodes": nodes
                })
                gui_queue.put({
                    "type": "log", 
                    "message": f"📋 获取节点列表成功 ({len(nodes)} 个节点)"
                })
            except Exception as e:
                print(f"⚠️  获取节点列表失败: {str(e)}")
                time.sleep(2)
                continue

            time.sleep(HEARTBEAT_INTERVAL)
        except Exception as e:
            print(f"❌ 节点管理器异常: {str(e)}")
            time.sleep(5)

def check_directory_server():
    """检查目录服务器是否可达"""
    if not directory_server_ip:
        return False
    try:
        import requests
        resp = requests.get(f"http://{directory_server_ip}:{DIRECTORY_SERVER_PORT}/api/nodes", timeout=2)
        return resp.status_code == 200
    except Exception:
        return False

# --- 竞速服务器 ---
def handle_race_client(conn, addr):
    """处理单个竞速客户端连接"""
    client_id = f"{addr[0]}:{addr[1]}"
    print(f"🔗 客户端连接: {client_id}")
    race_clients[client_id] = conn
    
    try:
        while True:
            data = conn.recv(1024)
            if not data:
                break
            
            # 解析消息
            try:
                message = json.loads(data.decode('utf-8'))
                message['from'] = client_id
                race_queue.put(message)
            except json.JSONDecodeError:
                print(f"❌ 无效的JSON消息: {data}")
    except Exception as e:
        print(f"❌ 客户端处理错误: {e}")
    finally:
        print(f"🔌 客户端断开: {client_id}")
        if client_id in race_clients:
            del race_clients[client_id]
        conn.close()

def run_race_server():
    """运行竞速服务器"""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('', RACE_SERVER_PORT))
    server.listen(5)
    print(f"🏁 竞速服务器运行在端口 {RACE_SERVER_PORT}")
    
    while True:
        try:
            conn, addr = server.accept()
            client_thread = threading.Thread(target=handle_race_client, args=(conn, addr), daemon=True)
            client_thread.start()
        except Exception as e:
            print(f"❌ 服务器错误: {e}")
            break

# --- 竞速客户端 ---
def send_race_message(ip, port, message):
    """发送竞速消息到指定节点"""
    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client.settimeout(3)
        client.connect((ip, port))
        client.sendall(json.dumps(message).encode('utf-8'))
        client.close()
        return True
    except Exception as e:
        print(f"❌ 发送消息失败: {e}")
        return False

# --- 初始化和启动函数 ---
def init_p2p_system(gui_queue):
    """初始化P2P系统"""
    # 启动选举响应监听线程
    election_thread = threading.Thread(target=listen_for_election, daemon=True)
    election_thread.start()
    
    # 执行目录服务器选举
    elect_directory_server()
    
    # 启动目录服务器（若当选）
    directory_thread = threading.Thread(target=run_directory_server, daemon=True)
    directory_thread.start()
    
    # 启动竞速服务器
    race_server_thread = threading.Thread(target=run_race_server, daemon=True)
    race_server_thread.start()
    
    # 启动节点管理器
    node_manager_thread = threading.Thread(target=node_manager_task, args=(gui_queue,), daemon=True)
    node_manager_thread.start()
    
    return True

# --- 主函数（测试用） ---
if __name__ == '__main__':
    # 测试P2P系统
    init_p2p_system(queue.Queue())
    print("P2P系统初始化完成")
    while True:
        time.sleep(1)
