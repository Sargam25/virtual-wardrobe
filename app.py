import os
import uuid
import requests
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from werkzeug.utils import secure_filename
from models import db, User, Item, Outfit, PlannedLook
from rembg import remove
from PIL import Image
import io

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///virtual_stylist.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['SECRET_KEY'] = 'boutique_secret_key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'

db.init_app(app)

# Helper: Create upload directory
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Database Setup logic
def init_db():
    with app.app_context():
        db.create_all()
        # Seed Data on first run if no user exists
        if not User.query.first():
            demo = User(username='guest')
            demo.set_password('password')
            db.session.add(demo)
            db.session.commit()
            
            tops = ["Blue Shirt", "White T-Shirt", "Black Hoodie", "Red Blouse", "Green Polo"]
            bottoms = ["Black Jeans", "Blue Jeans", "Grey Chinos", "Black Shorts", "White Skirt"]
            colors = ["Blue", "White", "Black", "Red", "Green"]
            
            for i in range(5):
                db.session.add(Item(
                    user_id=demo.id, category='Tops',
                    image_url=f"https://images.unsplash.com/photo-1596755094514-f87e34085b2c?w=400&q=80&idx={i}",
                    color=colors[i], style="Casual"
                ))
                db.session.add(Item(
                    user_id=demo.id, category='Bottoms',
                    image_url=f"https://images.unsplash.com/photo-1541099649105-f69ad21f3246?w=400&q=80&idx={i}",
                    color=colors[i], style="Minimalist"
                ))
            db.session.commit()

# --- Auth Routes ---
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if User.query.filter_by(username=username).first():
            flash('Username already exists')
            return redirect(url_for('register'))
        new_user = User(username=username)
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()
        flash('Registration successful')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            return redirect(url_for('index'))
        flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

# --- App Routes ---
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    
    weather_data = {"temp": "--", "condition": "Unknown"}
    try:
        res = requests.get("https://api.open-meteo.com/v1/forecast?latitude=51.5074&longitude=-0.1278&current_weather=true", timeout=5)
        if res.status_code == 200:
            curr = res.json().get('current_weather', {})
            weather_data["temp"] = curr.get('temperature')
            weather_data["condition"] = "Clear" if curr.get('weathercode') < 3 else "Cloudy"
    except: pass

    suggestion = None
    items = Item.query.filter_by(user_id=user.id).all()
    tops = [i for i in items if i.category == 'Tops']
    bottoms = [i for i in items if i.category == 'Bottoms']
    if tops and bottoms:
        suggestion = {"top": tops[0], "bottom": bottoms[0]}

    return render_template('index.html', user=user, weather=weather_data, suggestion=suggestion)

@app.route('/delete_item/<int:item_id>', methods=['DELETE'])
def delete_item(item_id):
    if 'user_id' not in session: return jsonify({"status": "error"}), 401
    item = Item.query.get_or_404(item_id)
    if item.user_id != session['user_id']: return jsonify({"status": "error"}), 403
    
    db.session.delete(item)
    db.session.commit()
    return jsonify({"status": "success"})

@app.route('/item/wear/<int:item_id>', methods=['POST'])
def wear_item(item_id):
    if 'user_id' not in session: return jsonify({"status": "error"}), 401
    item = Item.query.get_or_404(item_id)
    item.last_worn = datetime.now().strftime("%Y-%m-%d")
    db.session.commit()
    return jsonify({"status": "success", "date": item.last_worn})

@app.route('/closet', methods=['GET', 'POST'])
def closet():
    if 'user_id' not in session: return redirect(url_for('login'))
    user_id = session['user_id']

    if request.method == 'POST':
        file = request.files.get('photo')
        category = request.form.get('category')
        style = request.form.get('style', 'Casual')
        if file and file.filename != '':
            filename = secure_filename(f"{uuid.uuid4()}_{file.filename}")
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            
            try:
                input_image = Image.open(file)
                output_image = remove(input_image)
                output_image.save(filepath, "PNG")
                new_item = Item(user_id=user_id, category=category, image_url=f"/static/uploads/{filename}", color="Custom", style=style)
                db.session.add(new_item)
                db.session.commit()
                flash('Style item uploaded with background removal!')
            except Exception as e:
                flash(f'Processing error: {str(e)}')

    items = Item.query.filter_by(user_id=user_id).all()
    return render_template('closet.html', items=items)

@app.route('/outfits')
def outfits():
    if 'user_id' not in session: return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    items = Item.query.filter_by(user_id=user.id).all()
    tops = [i for i in items if i.category == 'Tops']
    bottoms = [i for i in items if i.category == 'Bottoms']
    generated = []
    for t in tops[:5]:
        for b in bottoms[:5]:
            generated.append({
                "id": f"{t.id}_{b.id}",
                "top": t, 
                "bottom": b, 
                "name": f"{t.color} {t.category} + {b.color} {b.category}"
            })
    
    return render_template('outfits.html', generated=generated)

@app.route('/inspo')
def inspo():
    # Hardcoded Gallery
    demo_outfits = [
        {"id": 1, "name": "Minimalist Chic", "image": "https://images.unsplash.com/photo-1515886657613-9f3515b0c78f?w=400", "desc": "Clean lines and neutral tones."},
        {"id": 2, "name": "Urban Edge", "image": "https://images.unsplash.com/photo-1552374196-1ab2a1c593e8?w=400", "desc": "Streetwear essentials with a twist."},
        {"id": 3, "name": "Evening Gala", "image": "https://images.unsplash.com/photo-1566206091558-7f218b696731?w=400", "desc": "Statement pieces for late nights."},
        {"id": 4, "name": "Business Casual", "image": "https://images.unsplash.com/photo-1485230895905-ec40ba36b9bc?w=400", "desc": "Professional yet comfortable."},
        {"id": 5, "name": "Beach Breeze", "image": "https://images.unsplash.com/photo-1475178626620-a4d074967452?w=400", "desc": "Lightweight fabrics for sunny days."},
        {"id": 6, "name": "Winter Layering", "image": "https://images.unsplash.com/photo-1483985988355-763728e1935b?w=400", "desc": "Stay warm without losing style."}
    ]
    return render_template('inspo.html', outfits=demo_outfits)

@app.route('/planner')
def planner():
    if 'user_id' not in session: return redirect(url_for('login'))
    planned_looks = PlannedLook.query.filter_by(user_id=session['user_id']).order_by(PlannedLook.date_str).all()
    # Serialize to dicts for easy JS integration if needed, or pass directly to template
    looks_data = [{"id": l.id, "name": l.name, "date": l.date_str} for l in planned_looks]
    return render_template('planner.html', planned_looks=looks_data)

@app.route('/planner/add', methods=['POST'])
def add_planned_look():
    if 'user_id' not in session: return jsonify({"status": "error"}), 401
    data = request.json
    new_look = PlannedLook(user_id=session['user_id'], name=data['name'], date_str=data['date'])
    db.session.add(new_look)
    db.session.commit()
    return jsonify({"status": "success", "id": new_look.id, "name": new_look.name, "date": new_look.date_str})

@app.route('/planner/delete/<int:look_id>', methods=['DELETE'])
def delete_planned_look(look_id):
    if 'user_id' not in session: return jsonify({"status": "error"}), 401
    look = PlannedLook.query.get_or_404(look_id)
    if look.user_id != session['user_id']: return jsonify({"status": "error"}), 403
    db.session.delete(look)
    db.session.commit()
    return jsonify({"status": "success"})

if __name__ == '__main__':
    init_db()
    app.run(host='0.0.0.0', port=5000, debug=True)
