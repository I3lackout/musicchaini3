"""
Sitemap generator for MusicChain SEO
Generates XML sitemap for search engines
"""

from flask import Blueprint, Response, request
from datetime import datetime
from sqlalchemy import func

from blockchain_models import db, User, Track

# Create blueprint
sitemap_bp = Blueprint('sitemap', __name__)


@sitemap_bp.route('/sitemap.xml')
def sitemap():
    """
    Generate XML sitemap for search engines
    Includes all important pages: artists, tracks, rankings
    """
    base_url = request.host_url.rstrip('/')
    
    # Static pages
    static_urls = [
        {'loc': f'{base_url}/', 'priority': '1.0', 'changefreq': 'daily'},
        {'loc': f'{base_url}/ranking/top-artists', 'priority': '0.9', 'changefreq': 'daily'},
        {'loc': f'{base_url}/ranking/top-tracks', 'priority': '0.9', 'changefreq': 'daily'},
        {'loc': f'{base_url}/ranking/top-earners', 'priority': '0.8', 'changefreq': 'daily'},
        {'loc': f'{base_url}/ranking/rising-artists', 'priority': '0.8', 'changefreq': 'daily'},
    ]
    
    # Get all active users (artists)
    users = db.session.query(User.username, User.updated_at)\
        .filter(User.is_deleted == False)\
        .all()
    
    # Get all active tracks
    tracks = db.session.query(Track.id, Track.updated_at)\
        .filter(Track.is_deleted == False)\
        .all()
    
    # Build sitemap XML
    xml_content = '<?xml version="1.0" encoding="UTF-8"?>\n'
    xml_content += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    
    # Add static URLs
    for url in static_urls:
        xml_content += f'  <url>\n'
        xml_content += f'    <loc>{url["loc"]}</loc>\n'
        xml_content += f'    <priority>{url["priority"]}</priority>\n'
        xml_content += f'    <changefreq>{url["changefreq"]}</changefreq>\n'
        xml_content += f'    <lastmod>{datetime.utcnow().strftime("%Y-%m-%d")}</lastmod>\n'
        xml_content += f'  </url>\n'
    
    # Add artist pages (limit to top 1000 for performance)
    for user in users[:1000]:
        lastmod = user.updated_at.strftime("%Y-%m-%d") if user.updated_at else datetime.utcnow().strftime("%Y-%m-%d")
        xml_content += f'  <url>\n'
        xml_content += f'    <loc>{base_url}/artist/{user.username}</loc>\n'
        xml_content += f'    <priority>0.7</priority>\n'
        xml_content += f'    <changefreq>weekly</changefreq>\n'
        xml_content += f'    <lastmod>{lastmod}</lastmod>\n'
        xml_content += f'  </url>\n'
    
    # Add track pages (limit to top 1000 for performance)
    for track in tracks[:1000]:
        lastmod = track.updated_at.strftime("%Y-%m-%d") if track.updated_at else datetime.utcnow().strftime("%Y-%m-%d")
        xml_content += f'  <url>\n'
        xml_content += f'    <loc>{base_url}/track/{track.id}</loc>\n'
        xml_content += f'    <priority>0.6</priority>\n'
        xml_content += f'    <changefreq>weekly</changefreq>\n'
        xml_content += f'    <lastmod>{lastmod}</lastmod>\n'
        xml_content += f'  </url>\n'
    
    xml_content += '</urlset>'
    
    return Response(xml_content, mimetype='application/xml')


@sitemap_bp.route('/robots.txt')
def robots_txt():
    """
    Generate robots.txt for search engine crawlers
    """
    base_url = request.host_url.rstrip('/')
    
    content = """User-agent: *
Allow: /
Disallow: /admin/
Disallow: /api/
Disallow: /static/
Disallow: /flask_session/

Sitemap: {base_url}/sitemap.xml

# Crawl-delay: 1
""".format(base_url=base_url)
    
    return Response(content, mimetype='text/plain')
