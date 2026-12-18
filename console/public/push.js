// Ignore all unrecognised payloads and always open the protected console root.
self.addEventListener('push',event=>{
  const allowed=['New card','New sensitive card','Re-check failed','Scan failing','Card expiring'];
  const text=event.data?.text();
  event.waitUntil(self.registration.showNotification('The Punjab Index',{
    body:allowed.includes(text)?text:'Open the editorial inbox',tag:'index-inbox'
  }));
});
self.addEventListener('notificationclick',event=>{
  event.notification.close();
  event.waitUntil(self.clients.openWindow(new URL('/',self.location.origin).href));
});
