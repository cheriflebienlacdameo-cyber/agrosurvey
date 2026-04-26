"""
AgroSurvey Pro — Backend Flask
TP INF232 EC2 — Application de collecte de données agricoles
"""

from flask import Flask, request, jsonify, render_template, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime
import os
import random
import string

# ─── App Config ────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///agrosurvey.db")
# Railway donne postgresql://, SQLAlchemy veut postgresql+psycopg2://
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "agrosurvey-secret-2024")

db = SQLAlchemy(app)

# ─── Models ────────────────────────────────────────────────────
class Enquete(db.Model):
    __tablename__ = "enquetes"

    id            = db.Column(db.Integer, primary_key=True)
    reference     = db.Column(db.String(20), unique=True, nullable=False)
    date_creation = db.Column(db.DateTime, default=datetime.utcnow)

    # Étape 1 — Exploitant
    prenom    = db.Column(db.String(100), nullable=False)
    nom       = db.Column(db.String(100), nullable=False)
    telephone = db.Column(db.String(30),  nullable=False)
    email     = db.Column(db.String(150))

    # Étape 2 — Exploitation
    region   = db.Column(db.String(50))
    commune  = db.Column(db.String(100))
    surface  = db.Column(db.Float)
    tenure   = db.Column(db.String(50))
    irrigation = db.Column(db.String(50))

    # Étape 3 — Production
    cultures   = db.Column(db.Text)   # JSON string
    annees     = db.Column(db.Integer)
    production = db.Column(db.Float)
    revenus    = db.Column(db.Float)
    emplois    = db.Column(db.Integer)

    # Étape 4 — Défis
    defis      = db.Column(db.Text)   # JSON string
    formation  = db.Column(db.String(100))
    priorite   = db.Column(db.Text)
    commentaire = db.Column(db.Text)

    def to_dict(self):
        import json
        return {
            "id":            self.id,
            "reference":     self.reference,
            "date":          self.date_creation.strftime("%d/%m/%Y"),
            "prenom":        self.prenom,
            "nom":           self.nom,
            "telephone":     self.telephone,
            "email":         self.email or "",
            "region":        self.region or "",
            "commune":       self.commune or "",
            "surface":       self.surface,
            "tenure":        self.tenure or "",
            "irrigation":    self.irrigation or "",
            "cultures":      json.loads(self.cultures) if self.cultures else [],
            "annees":        self.annees,
            "production":    self.production,
            "revenus":       self.revenus,
            "emplois":       self.emplois,
            "defis":         json.loads(self.defis) if self.defis else [],
            "formation":     self.formation or "",
            "priorite":      self.priorite or "",
            "commentaire":   self.commentaire or "",
        }


def gen_reference():
    today = datetime.now().strftime("%Y%m%d")
    code  = "".join(random.choices(string.ascii_uppercase + string.digits, k=5))
    return f"AGR-{today}-{code}"


# ─── Routes — Pages ────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


# ─── Routes — API ──────────────────────────────────────────────
@app.route("/api/enquetes", methods=["GET"])
def get_enquetes():
    """Liste toutes les enquêtes avec filtres optionnels."""
    q      = request.args.get("q", "").lower()
    region = request.args.get("region", "")
    page   = int(request.args.get("page", 1))
    per    = int(request.args.get("per", 20))

    query = Enquete.query

    if q:
        query = query.filter(
            db.or_(
                Enquete.prenom.ilike(f"%{q}%"),
                Enquete.nom.ilike(f"%{q}%"),
                Enquete.reference.ilike(f"%{q}%"),
                Enquete.commune.ilike(f"%{q}%"),
            )
        )
    if region:
        query = query.filter(Enquete.region == region)

    total     = query.count()
    enquetes  = query.order_by(Enquete.date_creation.desc()).paginate(page=page, per_page=per, error_out=False)

    return jsonify({
        "total":    total,
        "page":     page,
        "pages":    enquetes.pages,
        "enquetes": [e.to_dict() for e in enquetes.items],
    })


@app.route("/api/enquetes/<int:eid>", methods=["GET"])
def get_enquete(eid):
    """Détail d'une enquête."""
    e = Enquete.query.get_or_404(eid)
    return jsonify(e.to_dict())


@app.route("/api/enquetes", methods=["POST"])
def create_enquete():
    """Crée une nouvelle enquête."""
    import json
    data = request.get_json(force=True)

    # Validation minimale
    required = ["prenom", "nom", "telephone"]
    for field in required:
        if not data.get(field, "").strip():
            return jsonify({"error": f"Champ requis manquant : {field}"}), 400

    e = Enquete(
        reference   = gen_reference(),
        prenom      = data["prenom"].strip(),
        nom         = data["nom"].strip(),
        telephone   = data["telephone"].strip(),
        email       = data.get("email", "").strip(),
        region      = data.get("region", ""),
        commune     = data.get("commune", ""),
        surface     = float(data["surface"]) if data.get("surface") else None,
        tenure      = data.get("tenure", ""),
        irrigation  = data.get("irrigation", ""),
        cultures    = json.dumps(data.get("cultures", [])),
        annees      = int(data["annees"]) if data.get("annees") else None,
        production  = float(data["production"]) if data.get("production") else None,
        revenus     = float(data["revenus"]) if data.get("revenus") else None,
        emplois     = int(data["emplois"]) if data.get("emplois") else None,
        defis       = json.dumps(data.get("defis", [])),
        formation   = data.get("formation", ""),
        priorite    = data.get("priorite", ""),
        commentaire = data.get("commentaire", ""),
    )
    db.session.add(e)
    db.session.commit()
    return jsonify({"message": "Enquête enregistrée", "reference": e.reference, "id": e.id}), 201


@app.route("/api/enquetes/<int:eid>", methods=["DELETE"])
def delete_enquete(eid):
    """Supprime une enquête."""
    e = Enquete.query.get_or_404(eid)
    db.session.delete(e)
    db.session.commit()
    return jsonify({"message": "Supprimée"}), 200


@app.route("/api/stats", methods=["GET"])
def stats():
    """Statistiques globales pour le dashboard."""
    from sqlalchemy import func
    total    = Enquete.query.count()
    surface  = db.session.query(func.sum(Enquete.surface)).scalar() or 0
    emplois  = db.session.query(func.sum(Enquete.emplois)).scalar() or 0
    regions  = db.session.query(Enquete.region).distinct().count()
    revenus  = db.session.query(func.avg(Enquete.revenus)).scalar() or 0

    # Top régions
    top_regions = (
        db.session.query(Enquete.region, func.count(Enquete.id).label("nb"))
        .filter(Enquete.region.isnot(None))
        .group_by(Enquete.region)
        .order_by(db.desc("nb"))
        .limit(5)
        .all()
    )

    return jsonify({
        "total":       total,
        "surface":     round(float(surface), 2),
        "emplois":     int(emplois),
        "regions":     regions,
        "revenus_moy": round(float(revenus)),
        "top_regions": [{"region": r, "nb": n} for r, n in top_regions],
    })


@app.route("/api/health", methods=["GET"])
def health():
    return jsonify({"status": "ok", "app": "AgroSurvey Pro", "version": "1.0.0"})


# ─── Init DB & Run ─────────────────────────────────────────────
with app.app_context():
    db.create_all()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
