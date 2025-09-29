import os
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash, send_from_directory
from flask_sqlalchemy import SQLAlchemy


app = Flask(__name__)
app.config['SECRET_KEY'] = 'rahasia123'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///arsip.db'
app.config['UPLOAD_FOLDER'] = 'uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  

db = SQLAlchemy(app)


class Kategori(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nama = db.Column(db.String(100), unique=True, nullable=False)
    keterangan = db.Column(db.Text)

class Surat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    nomor_surat = db.Column(db.String(100))
    judul = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(200), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)
    kategori_id = db.Column(db.Integer, db.ForeignKey('kategori.id'), nullable=False)
    kategori = db.relationship('Kategori', backref=db.backref('surat_list', lazy=True))

# buat route
@app.route('/')
def index():
    q = request.args.get('q')
    if q:
        surat = Surat.query.filter(Surat.judul.contains(q)).all()
    else:
        surat = Surat.query.all()
    return render_template('index.html', surat=surat)

@app.route('/uploads/<filename>')
def uploads(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

# sqlnya
with app.app_context():
    db.create_all()
    if not Kategori.query.first():
        kategori_default = [
            Kategori(nama='Undangan', keterangan='Surat Undangan'),
            Kategori(nama='Pengumuman', keterangan='Surat Pengumuman'),
            Kategori(nama='Nota Dinas', keterangan='Surat Nota Dinas'),
            Kategori(nama='Pemberitahuan', keterangan='Surat Pemberitahuan')
        ]
        db.session.add_all(kategori_default)
        db.session.commit()
# route upload
@app.route('/archive/new', methods=['GET', 'POST'])
def upload_surat():
    kategori_list = Kategori.query.all()
    if request.method == 'POST':
        nomor_surat = request.form.get('nomor_surat')
        judul = request.form.get('judul')
        kategori_id = request.form.get('kategori')
        file = request.files.get('file')

        if not judul or not kategori_id or not file:
            flash('Semua field wajib diisi!', 'danger')
            return redirect(request.url)

        if not file.filename.lower().endswith('.pdf'):
            flash('Hanya file PDF yang diperbolehkan!', 'danger')
            return redirect(request.url)

        filename = f"{datetime.now().strftime('%Y%m%d%H%M%S')}_{file.filename}"
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))

        surat = Surat(
            nomor_surat=nomor_surat,
            judul=judul,
            kategori_id=kategori_id,
            filename=filename
        )
        db.session.add(surat)
        db.session.commit()
        flash('Data berhasil disimpan', 'success')
        return redirect(url_for('index'))

    return render_template('upload.html', kategori_list=kategori_list)


# route buat lihat
@app.route('/archive/<int:id>/view')
def view_surat(id):
    surat = Surat.query.get_or_404(id)
    return render_template('view.html', surat=surat)


# route donlod
@app.route('/archive/<int:id>/download')
def download_surat(id):
    surat = Surat.query.get_or_404(id)
    return send_from_directory(app.config['UPLOAD_FOLDER'], surat.filename, as_attachment=True)


# route hapus
@app.route('/archive/<int:id>/delete', methods=['POST'])
def delete_surat(id):
    surat = Surat.query.get_or_404(id)
    # hapus file fisik
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], surat.filename)
    if os.path.exists(file_path):
        os.remove(file_path)
    db.session.delete(surat)
    db.session.commit()
    flash('Data berhasil dihapus', 'success')
    return redirect(url_for('index'))


# route kategori
@app.route('/categories')
def list_kategori():
    q = request.args.get('q')
    if q:
        kategori_list = Kategori.query.filter(Kategori.nama.contains(q)).all()
    else:
        kategori_list = Kategori.query.all()
    return render_template('kategori.html', kategori_list=kategori_list)


@app.route('/category/new', methods=['GET', 'POST'])
def add_kategori():
    if request.method == 'POST':
        nama = request.form.get('nama')
        keterangan = request.form.get('keterangan')

        if not nama:
            flash('Nama kategori wajib diisi!', 'danger')
            return redirect(request.url)

        kategori = Kategori(nama=nama, keterangan=keterangan)
        db.session.add(kategori)
        db.session.commit()
        flash('Kategori berhasil disimpan', 'success')
        return redirect(url_for('list_kategori'))

    last_id = db.session.query(db.func.max(Kategori.id)).scalar() or 0
    next_id = last_id + 1

    return render_template('form_kategori.html', kategori=None, next_id=next_id)


@app.route('/category/<int:id>/edit', methods=['GET', 'POST'])
def edit_kategori(id):
    kategori = Kategori.query.get_or_404(id)
    if request.method == 'POST':
        nama = request.form.get('nama')
        keterangan = request.form.get('keterangan')
        if not nama:
            flash('Nama kategori wajib diisi!', 'danger')
            return redirect(request.url)

        kategori.nama = nama
        kategori.keterangan = keterangan
        db.session.commit()
        flash('Kategori berhasil diupdate', 'success')
        return redirect(url_for('list_kategori'))

    return render_template('form_kategori.html', kategori=kategori)


@app.route('/category/<int:id>/delete', methods=['POST'])
def delete_kategori(id):
    kategori = Kategori.query.get_or_404(id)
    if kategori.surat_list:
        flash('Kategori tidak bisa dihapus, masih ada arsip terkait!', 'danger')
        return redirect(url_for('list_kategori'))

    db.session.delete(kategori)
    db.session.commit()
    flash('Kategori berhasil dihapus', 'success')
    return redirect(url_for('list_kategori'))


# halaman profil
@app.route('/about')
def about():
    profil = {
        'nama': 'Qotrunnada Zakkiya Alya Ryandia Putri',
        'prodi': 'Manajemen Informatika',
        'nim': '2331730057',
        'tanggal': datetime.now().strftime('%d %B %Y'),
        'foto': url_for('static', filename='img/nada.png'),
    }
    return render_template('about.html', profil=profil)


if __name__ == '__main__':
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    app.run(debug=True)
