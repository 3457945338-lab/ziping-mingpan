const install = document.querySelector('#install'), add = document.querySelector('#add');
if(location.pathname.startsWith('/app')) install.open=true;
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js');
window.addEventListener('beforeinstallprompt', e=>{
 e.preventDefault(); add.hidden=false;
 add.onclick=async()=>{add.hidden=true;await e.prompt();};
});
