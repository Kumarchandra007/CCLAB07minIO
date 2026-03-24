import os
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from minio import Minio

app = Flask(__name__)

# ---------------- BLOCK STORAGE (Ceph simulation) ----------------
if os.path.exists("/mnt/block_volume"):
    BLOCK_STORAGE_PATH = "/mnt/block_volume/ecommerce.db"
else:
    BLOCK_STORAGE_PATH = os.path.join(os.getcwd(), "my_block_data", "ecommerce.db")

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{BLOCK_STORAGE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ---------------- OBJECT STORAGE (MinIO) ----------------
minio_client = Minio(
    os.getenv("MINIO_ENDPOINT", "localhost:9000"),
    access_key=os.getenv("MINIO_ROOT_USER", "admin_user"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD", "admin_password"),
    secure=False
)

# ✅ IMPORTANT: bucket name must be lowercase
BUCKET_NAME = "pes2ug23cs292"


# ---------------- DATABASE MODEL ----------------
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image_name = db.Column(db.String(120))


# ---------------- ROUTES ----------------
@app.route('/')
def home():
    return "E-commerce Lab is Running! Send a POST request to /product"


@app.route('/product', methods=['POST'])
def add_product():
    name = request.form.get('name')
    price = request.form.get('price')
    image = request.files.get('image')

    if not image:
        return jsonify({"error": "No image uploaded"}), 400

    temp_path = image.filename
    image.save(temp_path)

    try:
        # ---------------- BUCKET CREATION ----------------
        if not minio_client.bucket_exists(BUCKET_NAME):
            minio_client.make_bucket(BUCKET_NAME)
            print(f"Bucket '{BUCKET_NAME}' created")

        # ---------------- ✅ ADD METADATA ----------------
        file_metadata = {
            "x-amz-meta-product-name": str(name),
            "x-amz-meta-product-price": str(price)
        }

        # ---------------- UPLOAD TO MINIO ----------------
        minio_client.fput_object(
            BUCKET_NAME,
            image.filename,
            temp_path,
            metadata=file_metadata   # ✅ IMPORTANT LINE
        )

        # ---------------- SAVE TO DATABASE ----------------
        new_product = Product(
            name=name,
            price=price,
            image_name=image.filename
        )

        db.session.add(new_product)
        db.session.commit()

    except Exception as e:
        print("ERROR:", e)
        return jsonify({"error": str(e)}), 500

    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return jsonify({
        "status": "success",
        "message": "Structured data in Block, Image in Object with Metadata"
    })

# ---------------- MAIN ----------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    print("Running on http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000)