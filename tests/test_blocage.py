from recherche_pc.blocage import detecter_blocage


def test_429_est_un_mur_anti_bot():
    assert detecter_blocage(429, "") == "mur anti-bot"


def test_403_est_un_mur_anti_bot():
    assert detecter_blocage(403, "") == "mur anti-bot"


def test_page_avec_recaptcha_est_un_captcha():
    assert detecter_blocage(200, '<div class="g-recaptcha"></div>') == "captcha"


def test_page_normale_pas_de_blocage():
    assert detecter_blocage(200, "<html>offres</html>") is None


def test_captcha_cite_dans_un_script_n_est_pas_un_blocage():
    html = '<script>{"captchaConfig":{"useCaptcha":false}}</script><p>' + "Offre. " * 300 + "</p>"
    assert detecter_blocage(200, html) is None


def test_page_de_refus_est_un_blocage():
    assert detecter_blocage(200, "<title>Attention</title><h1>Sorry, you have been blocked</h1>") == "mur anti-bot"
