@app.route('/feature_request', methods=['GET', 'POST'])
@login_required
def feature_request():
    if request.method == 'GET':
        # Render the Feature Request form
        return render_template('feature_request.html', title="MusicChain - Feature Request")

    if request.method == 'POST':
        # Accept both JSON and form submissions
        if request.is_json:
            data = request.get_json()
            title = data.get('title')
            description = data.get('description')
        else:
            title = request.form.get('title')
            description = request.form.get('description')

        submitted_by = current_user.id  # safer than trusting user input

        # Validation
        if not title or not description:
            msg = "❌ Title and description are required."
            if request.is_json:
                return jsonify({"message": msg}), 400
            flash(msg, "error")
            return redirect(url_for('feature_request'))

        # Save to DB
        new_request = FeatureRequest(
            title=title,
            description=description,
            submitted_by=submitted_by
        )
        db.session.add(new_request)

        try:
            safe_commit(db.session)
        except Exception as e:
            db.session.rollback()
            msg = "❌ Failed to submit the Feature Request."
            if request.is_json:
                return jsonify({"message": msg}), 500
            flash(msg, "error")
            return redirect(url_for('feature_request'))

        msg = "✨ Feature request submitted successfully!"
        if request.is_json:
            return jsonify({"message": msg}), 201
        flash(msg, "success")
        return redirect(url_for('feature_request'))

@app.route("/report-bug", methods=["GET", "POST"])
@login_required
def report_bug():
    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]

        bug = BugReport(
            user_id=current_user.id,
            title=title,
            description=description
        )
        db.session.add(bug)
        safe_commit(db.session)
        flash("🐛 Bug report submitted!", "success")
        return redirect(url_for("report_bug"))

    # Show all existing bug reports
    reports = BugReport.query.order_by(BugReport.created_at.desc()).all()
    return render_template("report_bug.html", reports=reports)
