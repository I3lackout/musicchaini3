@app.route('/dashboard')
def dashboard():
    title = "MusicChain - Dashboard"
    
    # Check if user is authenticated
    if not current_user.is_authenticated:
        return render_template('disclaimer.html', title=title)
    
    # ---- Gather Stats ----
    total_users = User.query.count()
    iron_users = User.query.filter_by(badge='Iron').count()
    bronze_users = User.query.filter_by(badge='Bronze').count()
    silver_users = User.query.filter_by(badge='Silver').count()
    gold_users = User.query.filter_by(badge='Gold').count()
    platinum_users = User.query.filter_by(badge='Platinum').count()
    emerald_users = User.query.filter_by(badge='Emerald').count()
    diamond_users = User.query.filter_by(badge='Diamond').count()
    saphir_users = User.query.filter_by(badge='Saphir').count()

    threshold = datetime.utcnow() - timedelta(minutes=5)  # active within last 5 minutes
    currently_logged_in_users = User.query.filter(User.last_seen >= threshold).count()
    
    # Total balances
    total_mccc_balance = db.session.query(db.func.sum(User.mccc_balance)).scalar() or 0
    total_claimed_free_mccc = total_users * 1.03

    activated_mccc_sum = db.session.query(db.func.sum(User.activated_mccc)).scalar() or 0.0
    total_mccc_done = total_mccc_balance + activated_mccc_sum

    total_itc_balance = db.session.query(db.func.sum(User.itc_balance)).scalar() or 0
    total_pinteraction_balance = db.session.query(db.func.sum(User.pinteraction_balance)).scalar() or 0
    total_tinteraction_balance = db.session.query(db.func.sum(User.tinteraction_balance)).scalar() or 0
