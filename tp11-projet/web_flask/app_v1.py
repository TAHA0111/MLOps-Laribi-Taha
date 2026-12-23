"""Version pedagogique volontairement sans bornes ; ne pas utiliser en production."""
from web_flask.app import creer_app

app = creer_app(validation=False)
