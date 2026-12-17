document.addEventListener('DOMContentLoaded',()=>{
 const menu=document.querySelector('.menu-toggle'),nav=document.querySelector('.nav-links');
 if(menu&&nav)menu.addEventListener('click',()=>{const open=nav.classList.toggle('open');menu.setAttribute('aria-expanded',String(open));});

 const themeButton=document.querySelector('.theme-toggle');
 const setTheme=theme=>{document.documentElement.dataset.theme=theme;localStorage.setItem('ba-theme',theme);if(themeButton){themeButton.setAttribute('aria-label',theme==='dark'?'Switch to light theme':'Switch to dark theme');themeButton.textContent=theme==='dark'?'☼':'☾';}document.querySelectorAll('[data-theme-setting]').forEach(button=>{button.textContent=theme==='dark'?'Switch to light theme':'Switch to dark theme';button.setAttribute('aria-label',button.textContent);});};
 setTheme(localStorage.getItem('ba-theme')==='dark'?'dark':'light');
 document.querySelectorAll('.theme-toggle,[data-theme-setting]').forEach(button=>button.addEventListener('click',()=>setTheme(document.documentElement.dataset.theme==='dark'?'light':'dark')));

 const search=document.querySelector('[data-room-search]'),cards=[...document.querySelectorAll('[data-room-card]')],type=document.querySelector('[data-room-type]'),capacity=document.querySelector('[data-room-capacity]'),price=document.querySelector('[data-room-price]'),floorButtons=[...document.querySelectorAll('[data-floor-filter]')],ac=document.querySelector('[data-room-ac]');let selectedFloor='';
 const filter=()=>{const term=(search?.value||'').toLowerCase();cards.forEach(card=>card.hidden=!!((term&&!card.dataset.name.toLowerCase().includes(term))||(type?.value&&!card.dataset.roomTypes.split(',').includes(type.value))||(capacity?.value&&+card.dataset.capacity<+capacity.value)||(price?.value&&+card.dataset.price>+price.value)||(selectedFloor&&card.dataset.floor!==selectedFloor)||(ac?.value&&card.dataset.ac!==ac.value)));document.querySelectorAll('[data-floor-gallery]').forEach(section=>{section.hidden=!!(selectedFloor&&section.dataset.floorGallery!==selectedFloor);});const count=document.querySelector('[data-result-count]');if(count)count.textContent=`${cards.filter(card=>!card.hidden).length} stays found`;};
 [search,type,capacity,price,ac].filter(Boolean).forEach(control=>control.addEventListener('input',filter));floorButtons.forEach(button=>button.addEventListener('click',()=>{selectedFloor=button.dataset.floorFilter;floorButtons.forEach(tab=>{const active=tab===button;tab.classList.toggle('active',active);tab.setAttribute('aria-pressed',String(active));});filter();}));
 document.querySelectorAll('[data-gallery]').forEach(gallery=>{const buttons=[...gallery.querySelectorAll('[data-gallery-image]')],image=gallery.querySelector('[data-gallery-main]'),counter=gallery.querySelector('[data-gallery-count]');if(!buttons.length)return;let index=0;const show=next=>{index=(next+buttons.length)%buttons.length;image.classList.remove('gallery-slide-in');void image.offsetWidth;image.src=buttons[index].dataset.galleryImage;image.classList.add('gallery-slide-in');counter.textContent=`${index+1} / ${buttons.length}`;buttons.forEach((button,i)=>button.setAttribute('aria-current',String(i===index)));};gallery.querySelector('[data-gallery-prev]')?.addEventListener('click',()=>show(index-1));gallery.querySelector('[data-gallery-next]')?.addEventListener('click',()=>show(index+1));buttons.forEach((button,i)=>button.addEventListener('click',()=>show(i)));if(gallery.dataset.autoplay==='true'&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches){window.setInterval(()=>{if(!gallery.matches(':hover')&&!gallery.contains(document.activeElement)&&!document.hidden)show(index+1);},3600);}gallery.addEventListener('pointermove',event=>{if(event.pointerType==='touch')return;const box=gallery.getBoundingClientRect(),x=(event.clientX-box.left)/box.width-.5,y=(event.clientY-box.top)/box.height-.5;gallery.style.setProperty('--tilt-y',`${x*5}deg`);gallery.style.setProperty('--tilt-x',`${-y*4}deg`);});gallery.addEventListener('pointerleave',()=>{gallery.style.setProperty('--tilt-y','0deg');gallery.style.setProperty('--tilt-x','0deg');});});

 document.querySelectorAll('[data-room-film]').forEach(film=>{
  const cards=[...film.querySelectorAll('[data-room-film-card]')],count=film.querySelector('[data-room-film-count]'),toggle=film.querySelector('[data-room-film-toggle]'),reduceMotion=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(!cards.length)return;
  let index=0,paused=reduceMotion,timer;
  const render=()=>{
   cards.forEach((card,i)=>{const offset=(i-index+cards.length)%cards.length;card.classList.toggle('is-active',offset===0);card.classList.toggle('is-next',offset===1);card.classList.toggle('is-previous',offset===cards.length-1);card.setAttribute('aria-current',String(offset===0));});
   if(count)count.textContent=`${index+1} / ${cards.length}`;
   if(toggle){toggle.textContent=paused?'Play motion':'Pause motion';toggle.setAttribute('aria-pressed',String(paused));}
  };
  const move=step=>{index=(index+step+cards.length)%cards.length;render();};
  const schedule=()=>{window.clearInterval(timer);if(paused)return;timer=window.setInterval(()=>{if(!film.matches(':hover')&&!film.contains(document.activeElement)&&!document.hidden)move(1);},3000);};
  film.querySelector('[data-room-film-prev]')?.addEventListener('click',()=>move(-1));
  film.querySelector('[data-room-film-next]')?.addEventListener('click',()=>move(1));
  toggle?.addEventListener('click',()=>{paused=!paused;render();schedule();});
  cards.forEach((card,i)=>card.addEventListener('click',event=>{if(i===index)return;event.preventDefault();index=i;render();}));
  render();schedule();
 });

 document.querySelectorAll('[data-place-gallery]').forEach(gallery=>{
  const photos=[...gallery.querySelectorAll('[data-place-photo]')],count=gallery.querySelector('[data-place-count]'),credit=gallery.querySelector('[data-place-credit]');
  if(photos.length<2)return;
  let index=0;
  const show=next=>{
   index=(next+photos.length)%photos.length;
   photos.forEach((photo,i)=>{photo.hidden=i!==index;photo.classList.remove('place-slide-in');});
   const active=photos[index];void active.offsetWidth;active.classList.add('place-slide-in');
   if(count)count.textContent=`${index+1} / ${photos.length}`;
   if(credit)credit.href=active.dataset.creditUrl;
  };
  gallery.querySelector('[data-place-prev]')?.addEventListener('click',()=>show(index-1));
  gallery.querySelector('[data-place-next]')?.addEventListener('click',()=>show(index+1));
  if(!window.matchMedia('(prefers-reduced-motion: reduce)').matches){window.setInterval(()=>{if(!gallery.matches(':hover')&&!gallery.contains(document.activeElement)&&!document.hidden)show(index+1);},4500);}
 });


 const cardGalleries=[...document.querySelectorAll('[data-card-slideshow]')];
 if(cardGalleries.length&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches){window.setInterval(()=>{cardGalleries.forEach(gallery=>{if(gallery.closest('.room-card')?.hidden)return;const sources=[...gallery.querySelectorAll('[data-card-slide-image]')].map(item=>item.dataset.cardSlideImage),image=gallery.querySelector('[data-card-slide-main]'),count=gallery.querySelector('[data-card-slide-count]');if(sources.length<2)return;let index=Number(gallery.dataset.slideIndex||0);index=(index+1)%sources.length;gallery.dataset.slideIndex=String(index);image.classList.remove('card-slide-in');void image.offsetWidth;image.src=sources[index];image.classList.add('card-slide-in');count.textContent=`${index+1} / ${sources.length}`;});},4200);}
 document.querySelectorAll('[data-guest-details]').forEach(form=>{const idType=form.querySelector('[data-id-type]'),idNumber=form.querySelector('[data-id-number]'),mobile=form.querySelector('[data-mobile-number]');const checkId=()=>{const value=idNumber.value.replace(/\s+/g,'').toUpperCase();if(!value){idNumber.setCustomValidity('');return;}const valid=idType.value==='aadhaar'?/^\d{12}$/.test(value):/^[A-Z0-9]{6,20}$/.test(value);idNumber.setCustomValidity(valid?'':idType.value==='aadhaar'?'Enter the 12-digit Aadhaar number.':'Enter a 6–20 character passport number.');};const checkMobile=()=>{const digits=mobile.value.replace(/\D/g,'');mobile.setCustomValidity(!mobile.value||(digits.length>=10&&digits.length<=15)?'':'Enter a mobile number with 10–15 digits.');};idType.addEventListener('change',()=>{idNumber.placeholder=idType.value==='aadhaar'?'12-digit Aadhaar number':'Passport number';checkId();});idNumber.addEventListener('input',checkId);mobile.addEventListener('input',checkMobile);});
 document.querySelectorAll('[data-stay-date-form]').forEach(form=>{const start=form.querySelector('[name=check_in]'),end=form.querySelector('[name=check_out]');const sync=()=>{if(start.value){end.min=start.value;end.setCustomValidity(end.value&&end.value<=start.value?'Check-out must be after check-in.':'');}};start.addEventListener('change',sync);end.addEventListener('change',sync);form.addEventListener('submit',event=>{sync();if(!form.reportValidity())event.preventDefault();});});
 const revealPaymentQr=()=>{const panel=document.querySelector('[data-payment-qr]');if(!panel)return false;panel.hidden=false;panel.classList.add('payment-qr-reveal');const reduceMotion=window.matchMedia('(prefers-reduced-motion: reduce)').matches;panel.scrollIntoView({behavior:reduceMotion?'auto':'smooth',block:'nearest'});panel.focus({preventScroll:true});return true;};
 document.querySelectorAll('[data-date-check]').forEach(form=>{const start=form.querySelector('[name=check_in]'),end=form.querySelector('[name=check_out]'),estimate=form.querySelector('[data-estimate]'),rate=+form.dataset.rate;const update=()=>{if(start.value)end.min=start.value;end.setCustomValidity(start.value&&end.value&&end.value<=start.value?'Check-out must be after check-in.':'');if(estimate&&start.value&&end.value){const nights=(new Date(end.value)-new Date(start.value))/86400000;estimate.textContent=nights>0?`₹${(nights*rate).toLocaleString('en-IN')} · ${nights} nights`:'Select your dates';}};[start,end].forEach(input=>input?.addEventListener('change',update));form.addEventListener('submit',event=>{if(!form.reportValidity())event.preventDefault();else{event.preventDefault();if(!revealPaymentQr())alert('Booking requests will be enabled in a later backend phase.');}});});
 document.querySelectorAll('[data-demo-form]').forEach(form=>form.addEventListener('submit',event=>{event.preventDefault();if(form.reportValidity()&&!revealPaymentQr())alert('This form will connect to Flask in a later phase.');}));
});document.addEventListener('DOMContentLoaded',()=>{
 const form=document.querySelector('[data-login-form]');
 if(!form)return;
 const input=form.querySelector('#login-identity'),label=form.querySelector('[data-identity-label]'),password=form.querySelector('[data-login-password]'),notice=form.querySelector('[data-login-notice]');
 document.querySelectorAll('[data-auth-choice]').forEach(button=>button.addEventListener('click',()=>{
  const phone=button.dataset.authChoice==='phone';form.hidden=false;label.textContent=phone?'Phone number':'Email address';input.type=phone?'tel':'email';input.autocomplete=phone?'tel':'email';input.placeholder=phone?'+91 98765 43210':'you@example.com';input.value='';input.required=true;password.hidden=phone;password.querySelector('input').required=!phone;notice.textContent='';form.scrollIntoView({behavior:'smooth',block:'nearest'});input.focus();
 }));
 document.querySelector('[data-login-demo]')?.addEventListener('click',event=>{notice.textContent=event.currentTarget.dataset.loginDemo;form.hidden=false;form.scrollIntoView({behavior:'smooth',block:'nearest'});});
});
