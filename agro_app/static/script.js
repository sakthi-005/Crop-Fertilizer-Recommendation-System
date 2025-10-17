(function(){
  const I18N_STORAGE_KEY = 'agro_lang';
  const DEFAULT_LANG = localStorage.getItem(I18N_STORAGE_KEY) || 'en';

  function setLang(lang){
    localStorage.setItem(I18N_STORAGE_KEY, lang);
    fetch(`/static/lang/${lang}.json`).then(r=>r.json()).then(dict=>applyDict(dict));
  }

  function applyDict(dict){
    const map = {
      't_title': 'title',
      't_title_nav': 'title',
      't_nav_crop': 'crop',
      't_nav_fertilizer': 'fertilizer',
      't_lang': 'language',
      't_login': 'login',
      't_logout': 'logout',

      't_hero_title': 'hero_title',
      't_hero_sub': 'hero_sub',
      't_go_crop': 'crop',
      't_go_fert': 'fertilizer',

      't_card_crop_title': 'crop',
      't_card_crop_desc': 'card_crop_desc',
      't_card_crop_btn': 'start',

      't_card_fert_title': 'fertilizer',
      't_card_fert_desc': 'card_fert_desc',
      't_card_fert_btn': 'start',

      't_crop_title': 'crop',
      't_fert_title': 'fertilizer',
      't_temperature': 'temperature',
      't_humidity': 'humidity',
      't_ph': 'ph',
      't_rainfall': 'rainfall',
      't_predict': 'predict',

      't_register': 'register_title',
      't_login_title': 'login_title',
      't_username': 'username',
      't_password': 'password',
      't_register_btn': 'register',
      't_login_btn': 'login',
      't_have_account': 'have_account',
      't_create_account': 'create_account',

      't_result_title': 'result_title',
      't_result_crop': 'result_crop',
      't_result_fert': 'result_fert',
      't_back_home': 'back_home',

      't_footer': 'footer'
    };

    Object.entries(map).forEach(([id, key])=>{
      const el = document.getElementById(id);
      if(!el) return;
      if(dict[key]) el.textContent = dict[key];
    });
  }

  document.addEventListener('click', function(e){
    const a = e.target.closest('.lang-select');
    if(a){ e.preventDefault(); setLang(a.dataset.lang); }
  });

  // initial
  setLang(DEFAULT_LANG);
})();
