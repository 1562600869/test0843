#!/usr/bin/env python3
import sqlite3
import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'camera.db')
STATIC_DIR = os.path.dirname(os.path.abspath(__file__))

VALID_TYPES = {'机身', '镜头', '闪光灯', '三脚架', '滤镜', '配件'}
VALID_CONDITIONS = {'全新', '9成新', '8成新', '7成以下'}
VALID_PLATFORMS = {'闲鱼', '转转', '淘宝二手', '私下交易'}


def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS equipment (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            brand TEXT NOT NULL,
            type TEXT NOT NULL,
            condition TEXT NOT NULL,
            buy_price INTEGER NOT NULL,
            buy_date TEXT NOT NULL,
            sold INTEGER DEFAULT 0
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS sales (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            equipment_id INTEGER NOT NULL,
            sell_price INTEGER NOT NULL,
            platform TEXT NOT NULL,
            sell_date TEXT NOT NULL,
            FOREIGN KEY (equipment_id) REFERENCES equipment(id)
        )
    ''')
    
    conn.commit()
    conn.close()


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


class Handler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def send_static(self, path):
        try:
            with open(path, 'rb') as f:
                content = f.read()
            ext = os.path.splitext(path)[1]
            content_types = {
                '.html': 'text/html; charset=utf-8',
                '.js': 'application/javascript; charset=utf-8',
                '.css': 'text/css; charset=utf-8',
                '.json': 'application/json; charset=utf-8',
            }
            self.send_response(200)
            self.send_header('Content-Type', content_types.get(ext, 'application/octet-stream'))
            self.end_headers()
            self.wfile.write(content)
        except FileNotFoundError:
            self.send_response(404)
            self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/' or path == '':
            self.send_static(os.path.join(STATIC_DIR, 'index.html'))
            return
        elif path == '/app.js':
            self.send_static(os.path.join(STATIC_DIR, 'app.js'))
            return
        
        if path == '/api/equipment':
            conn = get_db()
            c = conn.cursor()
            c.execute('SELECT * FROM equipment ORDER BY buy_date DESC')
            rows = c.fetchall()
            conn.close()
            self.send_json([dict(row) for row in rows])
            return
        
        if path == '/api/holding':
            conn = get_db()
            c = conn.cursor()
            c.execute('SELECT * FROM equipment WHERE sold = 0 ORDER BY buy_date DESC')
            rows = c.fetchall()
            conn.close()
            self.send_json([dict(row) for row in rows])
            return
        
        if path == '/api/sales':
            conn = get_db()
            c = conn.cursor()
            c.execute('''
                SELECT s.*, e.name, e.brand, e.type, e.condition, e.buy_price, e.buy_date
                FROM sales s
                JOIN equipment e ON s.equipment_id = e.id
                ORDER BY s.sell_date DESC
            ''')
            rows = c.fetchall()
            conn.close()
            self.send_json([dict(row) for row in rows])
            return
        
        if path == '/api/profit':
            conn = get_db()
            c = conn.cursor()
            c.execute('''
                SELECT 
                    e.id, e.name, e.brand, e.type, e.condition, e.buy_price, e.buy_date,
                    s.sell_price, s.platform, s.sell_date,
                    (s.sell_price - e.buy_price) as profit
                FROM equipment e
                JOIN sales s ON e.id = s.equipment_id
                ORDER BY s.sell_date DESC
            ''')
            rows = c.fetchall()
            result = []
            total_buy = 0
            total_sell = 0
            for row in rows:
                d = dict(row)
                total_buy += d['buy_price']
                total_sell += d['sell_price']
                result.append(d)
            conn.close()
            self.send_json({
                'items': result,
                'total_buy': total_buy,
                'total_sell': total_sell,
                'total_profit': total_sell - total_buy
            })
            return
        
        if path == '/api/brand':
            brand = parse_qs(parsed.query).get('brand', [None])[0]
            if not brand:
                self.send_json({'error': 'brand required'}, 400)
                return
            conn = get_db()
            c = conn.cursor()
            c.execute('''
                SELECT 
                    e.id, e.name, e.brand, e.type, e.condition, e.buy_price, e.buy_date, e.sold,
                    s.sell_price, s.platform, s.sell_date,
                    CASE WHEN s.id IS NOT NULL THEN (s.sell_price - e.buy_price) ELSE NULL END as profit
                FROM equipment e
                LEFT JOIN sales s ON e.id = s.equipment_id
                WHERE e.brand = ?
                ORDER BY COALESCE(s.sell_date, e.buy_date) DESC
            ''', (brand,))
            rows = c.fetchall()
            conn.close()
            self.send_json([dict(row) for row in rows])
            return
        
        if path == '/api/brands':
            conn = get_db()
            c = conn.cursor()
            c.execute('SELECT DISTINCT brand FROM equipment ORDER BY brand')
            rows = c.fetchall()
            conn.close()
            self.send_json([row['brand'] for row in rows])
            return
        
        self.send_response(404)
        self.end_headers()

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}
        
        if path == '/api/equipment':
            required = ['name', 'brand', 'type', 'condition', 'buy_price', 'buy_date']
            for k in required:
                if k not in data:
                    self.send_json({'error': f'{k} required'}, 400)
                    return
            
            if data['type'] not in VALID_TYPES:
                self.send_json({'error': f'type must be one of: {", ".join(sorted(VALID_TYPES))}'}, 400)
                return
            
            if data['condition'] not in VALID_CONDITIONS:
                self.send_json({'error': f'condition must be one of: {", ".join(sorted(VALID_CONDITIONS))}'}, 400)
                return
            
            try:
                buy_price = int(data['buy_price'])
                if buy_price < 0:
                    raise ValueError()
            except (ValueError, TypeError):
                self.send_json({'error': 'buy_price must be a non-negative integer'}, 400)
                return
            
            conn = get_db()
            c = conn.cursor()
            c.execute('''
                INSERT INTO equipment (name, brand, type, condition, buy_price, buy_date)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                data['name'], data['brand'], data['type'], data['condition'],
                buy_price, data['buy_date']
            ))
            conn.commit()
            eq_id = c.lastrowid
            conn.close()
            
            self.send_json({'id': eq_id, 'status': 'ok'}, 201)
            return
        
        if path == '/api/sales':
            required = ['equipment_id', 'sell_price', 'platform', 'sell_date']
            for k in required:
                if k not in data:
                    self.send_json({'error': f'{k} required'}, 400)
                    return
            
            if data['platform'] not in VALID_PLATFORMS:
                self.send_json({'error': f'platform must be one of: {", ".join(sorted(VALID_PLATFORMS))}'}, 400)
                return
            
            try:
                sell_price = int(data['sell_price'])
                if sell_price <= 0:
                    raise ValueError()
            except (ValueError, TypeError):
                self.send_json({'error': 'sell_price must be a positive integer'}, 400)
                return
            
            try:
                equipment_id = int(data['equipment_id'])
            except (ValueError, TypeError):
                self.send_json({'error': 'equipment_id must be an integer'}, 400)
                return
            
            conn = get_db()
            c = conn.cursor()
            
            c.execute('SELECT sold, buy_date FROM equipment WHERE id = ?', (equipment_id,))
            eq = c.fetchone()
            if not eq:
                conn.close()
                self.send_json({'error': 'equipment not found'}, 404)
                return
            if eq['sold']:
                conn.close()
                self.send_json({'error': 'equipment already sold'}, 400)
                return
            
            if data['sell_date'] <= eq['buy_date']:
                conn.close()
                self.send_json({'error': 'sell_date must be later than buy_date'}, 400)
                return
            
            c.execute('''
                INSERT INTO sales (equipment_id, sell_price, platform, sell_date)
                VALUES (?, ?, ?, ?)
            ''', (
                equipment_id, sell_price,
                data['platform'], data['sell_date']
            ))
            
            c.execute('UPDATE equipment SET sold = 1 WHERE id = ?', (equipment_id,))
            conn.commit()
            sale_id = c.lastrowid
            conn.close()
            
            self.send_json({'id': sale_id, 'status': 'ok'}, 201)
            return
        
        self.send_response(404)
        self.end_headers()

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path.startswith('/api/equipment/'):
            eq_id = int(path.split('/')[-1])
            conn = get_db()
            c = conn.cursor()
            c.execute('SELECT sold FROM equipment WHERE id = ?', (eq_id,))
            eq = c.fetchone()
            if not eq:
                conn.close()
                self.send_json({'error': 'not found'}, 404)
                return
            if eq['sold']:
                c.execute('DELETE FROM sales WHERE equipment_id = ?', (eq_id,))
            c.execute('DELETE FROM equipment WHERE id = ?', (eq_id,))
            conn.commit()
            conn.close()
            self.send_json({'status': 'ok'})
            return
        
        self.send_response(404)
        self.end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()


def main():
    init_db()
    server = HTTPServer(('127.0.0.1', 7900), Handler)
    print('Server running at http://localhost:7900')
    server.serve_forever()


if __name__ == '__main__':
    main()
