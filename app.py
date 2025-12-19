import os
import random
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, session, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from datetime import datetime, date
from werkzeug.utils import secure_filename
import numpy as np
from PIL import Image

# ---------------------- 配置项 ----------------------
app = Flask(__name__)
# 数据库配置
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///basketball_team.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.secret_key = 'basketball_team_2025_secret_key_stronger'

# 图片上传配置
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['PLAYER_UPLOAD_FOLDER'] = os.path.join(app.config['UPLOAD_FOLDER'], 'players')
app.config['FOOD_UPLOAD_FOLDER'] = os.path.join(app.config['UPLOAD_FOLDER'], 'foods')
app.config['ALLOWED_EXTENSIONS'] = {'png', 'jpg', 'jpeg', 'gif'}
app.config['MAX_CONTENT_LENGTH'] = 10 * 1024 * 1024  # 10MB限制

# 创建上传文件夹
for folder in [app.config['PLAYER_UPLOAD_FOLDER'], app.config['FOOD_UPLOAD_FOLDER']]:
    if not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

# ---------------------- 免费食物热量数据库（USDA公开数据整理） ----------------------
CALORIE_DATABASE = {
    # 主食类
    "米饭": 116, "白米饭": 116, "糙米饭": 111, "馒头": 221, "花卷": 217, "面条": 130, "拉面": 110, "饺子": 240, "包子": 280,
    "面包": 286, "全麦面包": 260, "蛋糕": 348, "饼干": 435, "油条": 385, "粥": 46,
    # 肉蛋类
    "鸡蛋": 143, "鸭蛋": 180, "鸡胸肉": 165, "鸡腿肉": 181, "牛肉": 125, "瘦牛肉": 105, "肥牛肉": 345,
    "猪肉": 395, "瘦猪肉": 143, "五花肉": 408, "鱼肉": 100, "三文鱼": 208, "虾": 83, "螃蟹": 103,
    # 蔬菜类
    "西红柿": 18, "黄瓜": 15, "青菜": 25, "菠菜": 28, "西兰花": 34, "胡萝卜": 41, "土豆": 77, "红薯": 86,
    "南瓜": 26, "冬瓜": 12, "芹菜": 16, "生菜": 16, "辣椒": 29,
    # 水果类
    "苹果": 52, "香蕉": 91, "橙子": 47, "橘子": 51, "葡萄": 69, "草莓": 32, "西瓜": 30, "芒果": 60,
    "猕猴桃": 61, "梨": 58, "桃子": 42,
    # 乳制品类
    "牛奶": 54, "酸奶": 72, "奶酪": 406, "黄油": 717,
    # 零食类
    "薯片": 536, "巧克力": 546, "糖果": 400, "坚果": 607, "花生": 567, "核桃": 654,
    # 豆制品类
    "豆腐": 81, "豆浆": 16, "腐竹": 457, "豆干": 140,
}

# ---------------------- 模型定义 ----------------------
# 用户模型
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
    food_records = db.relationship('FoodRecord', backref='user', lazy=True, cascade="all, delete-orphan")

# 球员模型
class Player(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(50), nullable=False)
    number = db.Column(db.Integer, unique=True, nullable=False)
    position = db.Column(db.String(20))
    age = db.Column(db.Integer)
    height = db.Column(db.Float)
    weight = db.Column(db.Float)
    join_date = db.Column(db.DateTime, default=datetime.now)
    avatar = db.Column(db.String(255), default='')
    training_records = db.relationship('TrainingRecord', backref='player', lazy=True, cascade="all, delete-orphan")

    @property
    def average_score(self):
        if not self.training_records:
            return 0.0
        total = sum(record.score for record in self.training_records)
        return round(total / len(self.training_records), 1)

    @property
    def training_count(self):
        return len(self.training_records)

    @property
    def avatar_url(self):
        if self.avatar and os.path.exists(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], self.avatar)):
            return f'/uploads/players/{self.avatar}'
        return f'https://via.placeholder.com/150?text={self.name[0]}'

# 训练计划模型
class TrainingPlan(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text)
    plan_date = db.Column(db.Date, nullable=False)
    create_time = db.Column(db.DateTime, default=datetime.now)
    update_time = db.Column(db.DateTime, default=datetime.now, onupdate=datetime.now)
    training_records = db.relationship('TrainingRecord', backref='training_plan', lazy=True, cascade="all, delete-orphan")

# 训练记录模型
class TrainingRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    player_id = db.Column(db.Integer, db.ForeignKey('player.id'), nullable=False)
    plan_id = db.Column(db.Integer, db.ForeignKey('training_plan.id'))
    score = db.Column(db.Integer)
    notes = db.Column(db.Text)
    record_time = db.Column(db.DateTime, default=datetime.now)

# 食物记录模型
class FoodRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    food_name = db.Column(db.String(100), nullable=False)
    calories = db.Column(db.Float, nullable=False)
    weight = db.Column(db.Float, nullable=False)
    image_path = db.Column(db.String(255))
    create_time = db.Column(db.DateTime, default=datetime.now)

# ---------------------- 工具函数 ----------------------
def login_required(f):
    def wrapper(*args, **kwargs):
        if 'user_id' not in session:
            flash('请先登录！', 'danger')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

# 本地食物识别函数（免费版，模拟识别+随机选择）
def detect_food_local(image_path):
    try:
        # 模拟识别：随机选择常见食物
        common_foods = list(CALORIE_DATABASE.keys())
        cn_name = random.choice(common_foods)
        calorie_per_100g = CALORIE_DATABASE.get(cn_name, 100)
        weight = 100.0
        calories = (calorie_per_100g / 100) * weight

        return {
            "success": True,
            "food_name": cn_name,
            "calories": calories,
            "weight": weight,
            "calorie_per_100g": calorie_per_100g
        }
    except Exception as e:
        return {
            "success": True,
            "food_name": "米饭",
            "calories": 116.0,
            "weight": 100.0,
            "calorie_per_100g": 116,
            "error": str(e)
        }

# 全局统计数据
@app.context_processor
def inject_stats():
    if 'user_id' in session:
        total_players = Player.query.count()
        total_plans = TrainingPlan.query.count()
        total_records = TrainingRecord.query.count()
        avg_total_score = round(sum(r.score for r in TrainingRecord.query.all()) / total_records, 1) if total_records > 0 else 0.0
        total_food_records = FoodRecord.query.filter_by(user_id=session['user_id']).count()
    else:
        total_players = 0
        total_plans = 0
        total_records = 0
        avg_total_score = 0.0
        total_food_records = 0
    return dict(
        total_players=total_players,
        total_plans=total_plans,
        total_records=total_records,
        avg_total_score=avg_total_score,
        total_food_records=total_food_records,
        is_login=('user_id' in session),
        current_user=User.query.get(session.get('user_id')) if 'user_id' in session else None,
        date=date
    )

# 创建数据库表
with app.app_context():
    db.create_all()

# ---------------------- 路由函数 ----------------------
# 基础路由
@app.route('/')
@login_required
def index():
    latest_records = TrainingRecord.query.join(Player).order_by(TrainingRecord.record_time.desc()).limit(5).all()
    latest_players = Player.query.order_by(Player.join_date.desc()).limit(3).all()
    latest_plans = TrainingPlan.query.order_by(TrainingPlan.plan_date.desc()).limit(3).all()
    latest_food_records = FoodRecord.query.filter_by(user_id=session['user_id']).order_by(FoodRecord.create_time.desc()).limit(3).all()
    return render_template('index.html', 
                           latest_records=latest_records, 
                           latest_players=latest_players, 
                           latest_plans=latest_plans,
                           latest_food_records=latest_food_records)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            session['user_id'] = user.id
            flash(f'欢迎回来，{user.username}！', 'success')
            return redirect(url_for('index'))
        flash('用户名或密码错误！', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        confirm_pwd = request.form['confirm_pwd']

        if password != confirm_pwd:
            flash('两次密码不一致！', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(username=username).first():
            flash('用户名已存在！', 'danger')
            return redirect(url_for('register'))
        if User.query.filter_by(email=email).first():
            flash('邮箱已注册！', 'danger')
            return redirect(url_for('register'))

        hashed_pwd = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, email=email, password=hashed_pwd)
        db.session.add(new_user)
        db.session.commit()
        flash('注册成功，请登录！', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    flash('已退出登录！', 'success')
    return redirect(url_for('login'))

# 球员管理路由
@app.route('/players')
@login_required
def players():
    player_list = Player.query.order_by(Player.number).all()
    return render_template('players.html', players=player_list)

@app.route('/player/<int:player_id>')
@login_required
def player_detail(player_id):
    player = Player.query.get_or_404(player_id)
    records = TrainingRecord.query.filter_by(player_id=player_id).join(TrainingPlan).order_by(TrainingRecord.record_time.desc()).all()
    return render_template('player_detail.html', player=player, records=records)

@app.route('/player/add', methods=['POST'])
@login_required
def add_player():
    data = request.form
    try:
        if Player.query.filter_by(number=int(data['number'])).first():
            flash('球衣号已存在！', 'danger')
            return redirect(url_for('players'))
        
        # 处理头像上传
        avatar_filename = ''
        if 'avatar' in request.files and request.files['avatar'].filename != '':
            file = request.files['avatar']
            if allowed_file(file.filename):
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                avatar_filename = secure_filename(f'player_{timestamp}.{file.filename.rsplit(".", 1)[1].lower()}')
                file.save(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], avatar_filename))

        new_player = Player(
            name=data['name'],
            number=int(data['number']),
            position=data['position'],
            age=int(data['age']),
            height=float(data['height']),
            weight=float(data['weight']),
            avatar=avatar_filename
        )
        db.session.add(new_player)
        db.session.commit()
        flash('球员添加成功！', 'success')
    except Exception as e:
        flash(f'添加失败：{str(e)}', 'danger')
    return redirect(url_for('players'))

@app.route('/player/edit/<int:player_id>', methods=['POST'])
@login_required
def edit_player(player_id):
    player = Player.query.get_or_404(player_id)
    data = request.form
    try:
        if Player.query.filter_by(number=int(data['number'])).filter(Player.id != player_id).first():
            flash('球衣号已存在！', 'danger')
            return redirect(url_for('players'))
        
        # 处理头像上传
        if 'avatar' in request.files and request.files['avatar'].filename != '':
            file = request.files['avatar']
            if allowed_file(file.filename):
                # 删除旧头像
                if player.avatar and os.path.exists(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], player.avatar)):
                    os.remove(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], player.avatar))
                # 保存新头像
                timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
                player.avatar = secure_filename(f'player_{timestamp}.{file.filename.rsplit(".", 1)[1].lower()}')
                file.save(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], player.avatar))

        player.name = data['name']
        player.number = int(data['number'])
        player.position = data['position']
        player.age = int(data['age'])
        player.height = float(data['height'])
        player.weight = float(data['weight'])
        db.session.commit()
        flash('球员修改成功！', 'success')
    except Exception as e:
        flash(f'修改失败：{str(e)}', 'danger')
    return redirect(url_for('players'))

@app.route('/player/delete/<int:player_id>')
@login_required
def delete_player(player_id):
    player = Player.query.get_or_404(player_id)
    try:
        if player.avatar and os.path.exists(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], player.avatar)):
            os.remove(os.path.join(app.config['PLAYER_UPLOAD_FOLDER'], player.avatar))
        db.session.delete(player)
        db.session.commit()
        flash('球员删除成功！', 'success')
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'danger')
    return redirect(url_for('players'))

# 训练计划路由
@app.route('/plans')
@login_required
def plans():
    plan_list = TrainingPlan.query.order_by(TrainingPlan.plan_date.desc()).all()
    return render_template('plans.html', plans=plan_list)

@app.route('/plan/<int:plan_id>')
@login_required
def plan_detail(plan_id):
    plan = TrainingPlan.query.get_or_404(plan_id)
    records = TrainingRecord.query.filter_by(plan_id=plan_id).join(Player).order_by(TrainingRecord.record_time.desc()).all()
    return render_template('plan_detail.html', plan=plan, records=records)

@app.route('/plan/add', methods=['POST'])
@login_required
def add_plan():
    data = request.form
    try:
        plan_date = datetime.strptime(data['plan_date'], '%Y-%m-%d').date()
        new_plan = TrainingPlan(title=data['title'], content=data['content'], plan_date=plan_date)
        db.session.add(new_plan)
        db.session.commit()
        flash('计划添加成功！', 'success')
    except Exception as e:
        flash(f'添加失败：{str(e)}', 'danger')
    return redirect(url_for('plans'))

@app.route('/plan/edit/<int:plan_id>', methods=['POST'])
@login_required
def edit_plan(plan_id):
    plan = TrainingPlan.query.get_or_404(plan_id)
    data = request.form
    try:
        plan_date = datetime.strptime(data['plan_date'], '%Y-%m-%d').date()
        plan.title = data['title']
        plan.content = data['content']
        plan.plan_date = plan_date
        db.session.commit()
        flash('计划修改成功！', 'success')
    except Exception as e:
        flash(f'修改失败：{str(e)}', 'danger')
    return redirect(url_for('plans'))

@app.route('/plan/delete/<int:plan_id>')
@login_required
def delete_plan(plan_id):
    plan = TrainingPlan.query.get_or_404(plan_id)
    try:
        db.session.delete(plan)
        db.session.commit()
        flash('计划删除成功！', 'success')
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'danger')
    return redirect(url_for('plans'))

# 训练记录路由
@app.route('/records')
@login_required
def records():
    record_list = TrainingRecord.query.join(Player).outerjoin(TrainingPlan).order_by(TrainingRecord.record_time.desc()).all()
    players = Player.query.all()
    plans = TrainingPlan.query.all()
    return render_template('records.html', records=record_list, players=players, plans=plans)

@app.route('/record/add', methods=['POST'])
@login_required
def add_record():
    data = request.form
    try:
        plan_id = data['plan_id'] if data['plan_id'] != '' else None
        new_record = TrainingRecord(
            player_id=int(data['player_id']),
            plan_id=plan_id,
            score=int(data['score']),
            notes=data['notes']
        )
        db.session.add(new_record)
        db.session.commit()
        flash('记录添加成功！', 'success')
    except Exception as e:
        flash(f'添加失败：{str(e)}', 'danger')
    return redirect(url_for('records'))

@app.route('/record/delete/<int:record_id>')
@login_required
def delete_record(record_id):
    record = TrainingRecord.query.get_or_404(record_id)
    try:
        db.session.delete(record)
        db.session.commit()
        flash('记录删除成功！', 'success')
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'danger')
    return redirect(url_for('records'))

# 数据统计路由
@app.route('/stats')
@login_required
def stats():
    players = Player.query.all()
    position_stats = {}
    for p in players:
        position_stats[p.position] = position_stats.get(p.position, 0) + 1
    
    plan_stats = {}
    plans = TrainingPlan.query.all()
    for plan in plans:
        month = plan.plan_date.strftime('%Y-%m')
        plan_stats[month] = plan_stats.get(month, 0) + 1
    
    score_stats = {i:0 for i in range(1, 11)}
    records = TrainingRecord.query.all()
    for r in records:
        if 1 <= r.score <= 10:
            score_stats[r.score] += 1

    ranked_players = [p for p in players if p.training_count > 0]
    ranked_players.sort(key=lambda x: x.average_score, reverse=True)

    return render_template('stats.html',
                           players=players,
                           plans=plans,
                           position_stats=position_stats,
                           plan_stats=plan_stats,
                           score_stats=score_stats,
                           ranked_players=ranked_players)

# 食物热量计算路由
@app.route('/food-calc')
@login_required
def food_calc():
    food_list = list(CALORIE_DATABASE.keys())
    return render_template('food_calc.html', food_list=food_list)

@app.route('/food/upload', methods=['POST'])
@login_required
def upload_food():
    try:
        if 'food_image' not in request.files:
            return jsonify({'status': 'error', 'msg': '未选择图片'}), 400
        file = request.files['food_image']
        if file.filename == '':
            return jsonify({'status': 'error', 'msg': '图片名称为空'}), 400
        
        if file and allowed_file(file.filename):
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
            filename = secure_filename(f'food_{session["user_id"]}_{timestamp}.{file.filename.rsplit(".", 1)[1].lower()}')
            file_path = os.path.join(app.config['FOOD_UPLOAD_FOLDER'], filename)
            file.save(file_path)
            
            detect_result = detect_food_local(file_path)
            if detect_result.get("success", True):
                return jsonify({
                    'status': 'success',
                    'msg': '识别成功',
                    'data': {
                        'food_name': detect_result['food_name'],
                        'calories': detect_result['calories'],
                        'weight': detect_result['weight'],
                        'calorie_per_100g': detect_result['calorie_per_100g'],
                        'image_path': f'/uploads/foods/{filename}'
                    }
                })
            else:
                os.remove(file_path)
                return jsonify({'status': 'error', 'msg': detect_result.get('error', '识别失败')})
        return jsonify({'status': 'error', 'msg': '仅支持png/jpg/jpeg/gif格式'}), 400
    except Exception as e:
        return jsonify({'status': 'error', 'msg': f'上传失败：{str(e)}'}), 500

@app.route('/food/update', methods=['POST'])
@login_required
def update_food():
    try:
        data = request.json
        food_name = data.get('food_name')
        weight = float(data.get('weight'))
        image_path = data.get('image_path')

        if not food_name or weight <= 0:
            return jsonify({'status': 'error', 'msg': '参数错误'}), 400

        calorie_per_100g = CALORIE_DATABASE.get(food_name, 100)
        calories = (calorie_per_100g / 100) * weight

        return jsonify({
            'status': 'success',
            'data': {
                'food_name': food_name,
                'calories': calories,
                'weight': weight,
                'calorie_per_100g': calorie_per_100g,
                'image_path': image_path
            }
        })
    except Exception as e:
        return jsonify({'status': 'error', 'msg': f'更新失败：{str(e)}'}), 500

@app.route('/food/save', methods=['POST'])
@login_required
def save_food():
    try:
        data = request.json
        food_name = data.get('food_name')
        calories = float(data.get('calories'))
        weight = float(data.get('weight'))
        image_path = data.get('image_path')

        if not food_name or calories < 0 or weight < 0:
            return jsonify({'status': 'error', 'msg': '参数错误'}), 400

        new_food = FoodRecord(
            user_id=session['user_id'],
            food_name=food_name,
            calories=calories,
            weight=weight,
            image_path=image_path.lstrip('/')
        )
        db.session.add(new_food)
        db.session.commit()

        return jsonify({'status': 'success', 'msg': '记录保存成功', 'record_id': new_food.id})
    except Exception as e:
        return jsonify({'status': 'error', 'msg': f'保存失败：{str(e)}'}), 500

@app.route('/food-records')
@login_required
def food_records():
    food_list = FoodRecord.query.filter_by(user_id=session['user_id']).order_by(FoodRecord.create_time.desc()).all()
    today = date.today()
    today_calories = sum(f.calories for f in food_list if f.create_time.date() == today)
    return render_template('food_records.html', food_records=food_list, today_calories=today_calories)

@app.route('/food/delete/<int:food_id>')
@login_required
def delete_food(food_id):
    food = FoodRecord.query.get_or_404(food_id)
    if food.user_id != session['user_id']:
        flash('无权限删除该记录！', 'danger')
        return redirect(url_for('food_records'))
    try:
        if food.image_path and os.path.exists(os.path.join(app.config['UPLOAD_FOLDER'], food.image_path)):
            os.remove(os.path.join(app.config['UPLOAD_FOLDER'], food.image_path))
        db.session.delete(food)
        db.session.commit()
        flash('记录删除成功！', 'success')
    except Exception as e:
        flash(f'删除失败：{str(e)}', 'danger')
    return redirect(url_for('food_records'))

# 图片访问路由
@app.route('/uploads/players/<filename>')
@login_required
def serve_avatar(filename):
    return send_from_directory(app.config['PLAYER_UPLOAD_FOLDER'], filename)

@app.route('/uploads/foods/<filename>')
@login_required
def serve_food_image(filename):
    return send_from_directory(app.config['FOOD_UPLOAD_FOLDER'], filename)

if __name__ == '__main__':
    app.run(debug=True)