(function(){var e={context:void 0,registry:void 0,effects:void 0,done:!1,getContextId(){return t(this.context.count)},getNextContextId(){return t(this.context.count++)}};function t(t){let n=String(t),r=n.length-1;return e.context.id+(r?String.fromCharCode(96+r):``)+n}function n(t){e.context=t}function r(){return{...e.context,id:e.getNextContextId(),count:0}}var i=(e,t)=>e===t,a=Symbol(`solid-proxy`),o=typeof Proxy==`function`,s=Symbol(`solid-track`),c={equals:i},l=null,u=he,d=1,f=2,p={owned:null,cleanups:null,context:null,owner:null},m={},h=null,g=null,_=null,v=null,y=null,b=null,x=null,S=0;function C(e,t){let n=y,r=h,i=e.length===0,a=t===void 0?r:t,o=i?p:{owned:null,cleanups:null,context:a?a.context:null,owner:a},s=i?e:()=>e(()=>j(()=>be(o)));h=o,y=null;try{return I(s,!0)}finally{y=n,h=r}}function w(e,t){t=t?Object.assign({},c,t):c;let n={value:e,observers:null,observerSlots:null,comparator:t.equals||void 0};return[ce.bind(n),e=>(typeof e==`function`&&(e=g&&g.running&&g.sources.has(n)?e(n.tValue):e(n.value)),le(n,e))]}function T(e,t,n){let r=fe(e,t,!0,d);_&&g&&g.running?b.push(r):ue(r)}function E(e,t,n){let r=fe(e,t,!1,d);_&&g&&g.running?b.push(r):ue(r)}function D(e,t,n){u=_e;let r=fe(e,t,!1,d),i=se&&F(se);i&&(r.suspense=i),(!n||!n.render)&&(r.user=!0),x?x.push(r):ue(r)}function O(e,t,n){n=n?Object.assign({},c,n):c;let r=fe(e,t,!0,0);return r.observers=null,r.observerSlots=null,r.comparator=n.equals||void 0,_&&g&&g.running?(r.tState=d,b.push(r)):ue(r),ce.bind(r)}function k(e){return e&&typeof e==`object`&&`then`in e}function A(t,n,r){let i,a,o;typeof n==`function`?(i=t,a=n,o=r||{}):(i=!0,a=t,o=n||{});let s=null,c=m,l=null,u=!1,d=!1,f=`initialValue`in o,p=typeof i==`function`&&O(i),_=new Set,[v,b]=(o.storage||w)(o.initialValue),[x,S]=w(void 0),[C,E]=w(void 0,{equals:!1}),[D,A]=w(f?`ready`:`unresolved`);e.context&&(l=e.getNextContextId(),o.ssrLoadFrom===`initial`?c=o.initialValue:e.load&&e.has(l)&&(c=e.load(l)));function M(e,t,n,r){return s===e&&(s=null,r!==void 0&&(f=!0),(e===c||t===c)&&o.onHydrated&&queueMicrotask(()=>o.onHydrated(r,{value:t})),c=m,g&&e&&u?(g.promises.delete(e),u=!1,I(()=>{g.running=!0,N(t,n)},!1)):N(t,n)),t}function N(e,t){I(()=>{t===void 0&&b(()=>e),A(t===void 0?f?`ready`:`unresolved`:`errored`),S(t);for(let e of _.keys())e.decrement();_.clear()},!1)}function P(){let e=se&&F(se),t=v(),n=x();if(n!==void 0&&!s)throw n;return y&&!y.user&&e&&T(()=>{C(),s&&(e.resolved&&g&&u?g.promises.add(s):_.has(e)||(e.increment(),_.add(e)))}),t}function ee(e=!0){if(e!==!1&&d)return;d=!1;let t=p?p():i;if(u=g&&g.running,t==null||t===!1){M(s,j(v));return}g&&s&&g.promises.delete(s);let n,r=c===m?j(()=>{try{return a(t,{value:v(),refetching:e})}catch(e){n=e}}):c;if(n!==void 0){M(s,void 0,xe(n),t);return}else if(!k(r))return M(s,r,void 0,t),r;return s=r,`v`in r?(r.s===1?M(s,r.v,void 0,t):M(s,void 0,xe(r.v),t),r):(d=!0,queueMicrotask(()=>d=!1),I(()=>{A(f?`refreshing`:`pending`),E()},!1),r.then(e=>M(r,e,void 0,t),e=>M(r,void 0,xe(e),t)))}Object.defineProperties(P,{state:{get:()=>D()},error:{get:()=>x()},loading:{get(){let e=D();return e===`pending`||e===`refreshing`}},latest:{get(){if(!f)return P();let e=x();if(e&&!s)throw e;return v()}}});let ne=h;return p?T(()=>(ne=h,ee(!1))):ee(!1),[P,{refetch:e=>te(ne,()=>ee(e)),mutate:b}]}function j(e){if(!v&&y===null)return e();let t=y;y=null;try{return v?v.untrack(e):e()}finally{y=t}}function M(e,t,n){let r=Array.isArray(e),i,a=n&&n.defer;return n=>{let o;if(r){o=Array(e.length);for(let t=0;t<e.length;t++)o[t]=e[t]()}else o=e();if(a)return a=!1,n;let s=j(()=>t(o,i,n));return i=o,s}}function N(e){D(()=>j(e))}function P(e){return h===null||(h.cleanups===null?h.cleanups=[e]:h.cleanups.push(e)),e}function ee(){return h}function te(e,t){let n=h,r=y;h=e,y=null;try{return I(t,!0)}catch(e){Ce(e)}finally{h=n,y=r}}function ne(e){if(g&&g.running)return e(),g.done;let t=y,n=h;return Promise.resolve().then(()=>{y=t,h=n;let r;return(_||se)&&(r=g||={sources:new Set,effects:[],promises:new Set,disposed:new Set,queue:new Set,running:!0},r.done||=new Promise(e=>r.resolve=e),r.running=!0),I(e,!1),y=h=null,r?r.done:void 0})}var[re,ie]=w(!1);function ae(e,t){let n=Symbol(`context`);return{id:n,Provider:we(n),defaultValue:e}}function F(e){let t;return h&&h.context&&(t=h.context[e.id])!==void 0?t:e.defaultValue}function oe(e){let t=O(e),n=O(()=>R(t()));return n.toArray=()=>{let e=n();return Array.isArray(e)?e:e==null?[]:[e]},n}var se;function ce(){let e=g&&g.running;if(this.sources&&(e?this.tState:this.state))if((e?this.tState:this.state)===d)ue(this);else{let e=b;b=null,I(()=>ve(this),!1),b=e}if(y){let e=this.observers;if(!e||e[e.length-1]!==y){let t=e?e.length:0;y.sources?(y.sources.push(this),y.sourceSlots.push(t)):(y.sources=[this],y.sourceSlots=[t]),e?(e.push(y),this.observerSlots.push(y.sources.length-1)):(this.observers=[y],this.observerSlots=[y.sources.length-1])}}return e&&g.sources.has(this)?this.tValue:this.value}function le(e,t,n){let r=g&&g.running&&g.sources.has(e)?e.tValue:e.value;if(!e.comparator||!e.comparator(r,t)){if(g){let r=g.running;(r||!n&&g.sources.has(e))&&(g.sources.add(e),e.tValue=t),r||(e.value=t)}else e.value=t;e.observers&&e.observers.length&&I(()=>{for(let t=0;t<e.observers.length;t+=1){let n=e.observers[t],r=g&&g.running;r&&g.disposed.has(n)||((r?!n.tState:!n.state)&&(n.pure?b.push(n):x.push(n),n.observers&&ye(n)),r?n.tState=d:n.state=d)}if(b.length>1e6)throw b=[],Error()},!1)}return t}function ue(e){if(!e.fn)return;be(e);let t=S;de(e,g&&g.running&&g.sources.has(e)?e.tValue:e.value,t),g&&!g.running&&g.sources.has(e)&&queueMicrotask(()=>{I(()=>{g&&(g.running=!0),y=h=e,de(e,e.tValue,t),y=h=null},!1)})}function de(e,t,n){let r,i=h,a=y;y=h=e;try{r=e.fn(t)}catch(t){return e.pure&&(g&&g.running?(e.tState=d,e.tOwned&&e.tOwned.forEach(be),e.tOwned=void 0):(e.state=d,e.owned&&e.owned.forEach(be),e.owned=null)),e.updatedAt=n+1,Ce(t)}finally{y=a,h=i}(!e.updatedAt||e.updatedAt<=n)&&(e.updatedAt!=null&&`observers`in e?le(e,r,!0):g&&g.running&&e.pure?(g.sources.has(e)||(e.value=r),g.sources.add(e),e.tValue=r):e.value=r,e.updatedAt=n)}function fe(e,t,n,r=d,i){let a={fn:e,state:r,updatedAt:null,owned:null,sources:null,sourceSlots:null,cleanups:null,value:t,owner:h,context:h?h.context:null,pure:n};if(g&&g.running&&(a.state=0,a.tState=r),h===null||h!==p&&(g&&g.running&&h.pure?h.tOwned?h.tOwned.push(a):h.tOwned=[a]:h.owned?h.owned.push(a):h.owned=[a]),v&&a.fn){let e=a.fn,[t,n]=w(void 0,{equals:!1}),r=v.factory(e,n);P(()=>r.dispose());let i,o=()=>ne(n).then(()=>{i&&=(i.dispose(),void 0)});a.fn=n=>(t(),g&&g.running?(i||=v.factory(e,o),i.track(n)):r.track(n))}return a}function pe(e){let t=g&&g.running;if((t?e.tState:e.state)===0)return;if((t?e.tState:e.state)===f)return ve(e);if(e.suspense&&j(e.suspense.inFallback))return e.suspense.effects.push(e);let n=[e];for(;(e=e.owner)&&(!e.updatedAt||e.updatedAt<S);){if(t&&g.disposed.has(e))return;(t?e.tState:e.state)&&n.push(e)}for(let r=n.length-1;r>=0;r--){if(e=n[r],t){let t=e,i=n[r+1];for(;(t=t.owner)&&t!==i;)if(g.disposed.has(t))return}if((t?e.tState:e.state)===d)ue(e);else if((t?e.tState:e.state)===f){let t=b;b=null,I(()=>ve(e,n[0]),!1),b=t}}}function I(e,t){if(b)return e();let n=!1;t||(b=[]),x?n=!0:x=[],S++;try{let t=e();return me(n),t}catch(e){n||(x=null),b=null,Ce(e)}}function me(e){if(b&&=(_&&g&&g.running?ge(b):he(b),null),e)return;let t;if(g){if(!g.promises.size&&!g.queue.size){let e=g.sources,n=g.disposed;x.push.apply(x,g.effects),t=g.resolve;for(let e of x)`tState`in e&&(e.state=e.tState),delete e.tState;g=null,I(()=>{for(let e of n)be(e);for(let t of e){if(t.value=t.tValue,t.owned)for(let e=0,n=t.owned.length;e<n;e++)be(t.owned[e]);t.tOwned&&(t.owned=t.tOwned),delete t.tValue,delete t.tOwned,t.tState=0}ie(!1)},!1)}else if(g.running){g.running=!1,g.effects.push.apply(g.effects,x),x=null,ie(!0);return}}let n=x;x=null,n.length&&I(()=>u(n),!1),t&&t()}function he(e){for(let t=0;t<e.length;t++)pe(e[t])}function ge(e){for(let t=0;t<e.length;t++){let n=e[t],r=g.queue;r.has(n)||(r.add(n),_(()=>{r.delete(n),I(()=>{g.running=!0,pe(n)},!1),g&&(g.running=!1)}))}}function _e(t){let r,i=0;for(r=0;r<t.length;r++){let e=t[r];e.user?t[i++]=e:pe(e)}if(e.context){if(e.count){e.effects||=[],e.effects.push(...t.slice(0,i));return}n()}for(e.effects&&(e.done||!e.count)&&(t=[...e.effects,...t],i+=e.effects.length,delete e.effects),r=0;r<i;r++)pe(t[r])}function ve(e,t){let n=g&&g.running;n?e.tState=0:e.state=0;for(let r=0;r<e.sources.length;r+=1){let i=e.sources[r];if(i.sources){let e=n?i.tState:i.state;e===d?i!==t&&(!i.updatedAt||i.updatedAt<S)&&pe(i):e===f&&ve(i,t)}}}function ye(e){let t=g&&g.running;for(let n=0;n<e.observers.length;n+=1){let r=e.observers[n];(t?!r.tState:!r.state)&&(t?r.tState=f:r.state=f,r.pure?b.push(r):x.push(r),r.observers&&ye(r))}}function be(e){let t;if(e.sources)for(;e.sources.length;){let t=e.sources.pop(),n=e.sourceSlots.pop(),r=t.observers;if(r&&r.length){let e=r.pop(),i=t.observerSlots.pop();n<r.length&&(e.sourceSlots[i]=n,r[n]=e,t.observerSlots[n]=i)}}if(e.tOwned){for(t=e.tOwned.length-1;t>=0;t--)be(e.tOwned[t]);delete e.tOwned}if(g&&g.running&&e.pure)L(e,!0);else if(e.owned){for(t=e.owned.length-1;t>=0;t--)be(e.owned[t]);e.owned=null}if(e.cleanups){for(t=e.cleanups.length-1;t>=0;t--)e.cleanups[t]();e.cleanups=null}g&&g.running?e.tState=0:e.state=0}function L(e,t){if(t||(e.tState=0,g.disposed.add(e)),e.owned)for(let t=0;t<e.owned.length;t++)L(e.owned[t])}function xe(e){return e instanceof Error?e:Error(typeof e==`string`?e:`Unknown error`,{cause:e})}function Se(e,t,n){try{for(let n of t)n(e)}catch(e){Ce(e,n&&n.owner||null)}}function Ce(e,t=h){let n=l&&t&&t.context&&t.context[l],r=xe(e);if(!n)throw r;x?x.push({fn(){Se(r,n,t)},state:d}):Se(r,n,t)}function R(e){if(typeof e==`function`&&!e.length)return R(e());if(Array.isArray(e)){let t=[];for(let n=0;n<e.length;n++){let r=R(e[n]);if(Array.isArray(r))if(r.length<32768)t.push.apply(t,r);else for(let e=0;e<r.length;e++)t.push(r[e]);else t.push(r)}return t}return e}function we(e,t){return function(t){let n;return E(()=>n=j(()=>(h.context={...h.context,[e]:t.value},oe(()=>t.children))),void 0),n}}var z=Symbol(`fallback`);function Te(e){for(let t=0;t<e.length;t++)e[t]()}function Ee(e,t,n={}){let r=[],i=[],a=[],o=0,c=t.length>1?[]:null;return P(()=>Te(a)),()=>{let l=e()||[],u=l.length,d,f;return l[s],j(()=>{let e,t,s,m,h,g,_,v,y;if(u===0)o!==0&&(Te(a),a=[],r=[],i=[],o=0,c&&=[]),n.fallback&&(r=[z],i[0]=C(e=>(a[0]=e,n.fallback())),o=1);else if(o===0){for(i=Array(u),f=0;f<u;f++)r[f]=l[f],i[f]=C(p);o=u}else{for(s=Array(u),m=Array(u),c&&(h=Array(u)),g=0,_=Math.min(o,u);g<_&&r[g]===l[g];g++);for(_=o-1,v=u-1;_>=g&&v>=g&&r[_]===l[v];_--,v--)s[v]=i[_],m[v]=a[_],c&&(h[v]=c[_]);for(e=new Map,t=Array(v+1),f=v;f>=g;f--)y=l[f],d=e.get(y),t[f]=d===void 0?-1:d,e.set(y,f);for(d=g;d<=_;d++)y=r[d],f=e.get(y),f!==void 0&&f!==-1?(s[f]=i[d],m[f]=a[d],c&&(h[f]=c[d]),f=t[f],e.set(y,f)):a[d]();for(f=g;f<u;f++)f in s?(i[f]=s[f],a[f]=m[f],c&&(c[f]=h[f],c[f](f))):i[f]=C(p);i=i.slice(0,o=u),r=l.slice(0)}return i});function p(e){if(a[f]=e,c){let[e,n]=w(f);return c[f]=n,t(l[f],e)}return t(l[f])}}}var De=!1;function B(t,i){if(De&&e.context){let a=e.context;n(r());let o=j(()=>t(i||{}));return n(a),o}return j(()=>t(i||{}))}function Oe(){return!0}var ke={get(e,t,n){return t===a?n:e.get(t)},has(e,t){return t===a?!0:e.has(t)},set:Oe,deleteProperty:Oe,getOwnPropertyDescriptor(e,t){return{configurable:!0,enumerable:!0,get(){return e.get(t)},set:Oe,deleteProperty:Oe}},ownKeys(e){return e.keys()}};function Ae(e){return(e=typeof e==`function`?e():e)?e:{}}function je(){for(let e=0,t=this.length;e<t;++e){let t=this[e]();if(t!==void 0)return t}}function V(...e){let t=!1;for(let n=0;n<e.length;n++){let r=e[n];t||=!!r&&a in r,e[n]=typeof r==`function`?(t=!0,O(r)):r}if(o&&t)return new Proxy({get(t){for(let n=e.length-1;n>=0;n--){let r=Ae(e[n])[t];if(r!==void 0)return r}},has(t){for(let n=e.length-1;n>=0;n--)if(t in Ae(e[n]))return!0;return!1},keys(){let t=[];for(let n=0;n<e.length;n++)t.push(...Object.keys(Ae(e[n])));return[...new Set(t)]}},ke);let n={},r=Object.create(null);for(let t=e.length-1;t>=0;t--){let i=e[t];if(!i)continue;let a=Object.getOwnPropertyNames(i);for(let e=a.length-1;e>=0;e--){let t=a[e];if(t===`__proto__`||t===`constructor`)continue;let o=Object.getOwnPropertyDescriptor(i,t);if(!r[t])r[t]=o.get?{enumerable:!0,configurable:!0,get:je.bind(n[t]=[o.get.bind(i)])}:o.value===void 0?void 0:o;else{let e=n[t];e&&(o.get?e.push(o.get.bind(i)):o.value!==void 0&&e.push(()=>o.value))}}}let i={},s=Object.keys(r);for(let e=s.length-1;e>=0;e--){let t=s[e],n=r[t];n&&n.get?Object.defineProperty(i,t,n):i[t]=n?n.value:void 0}return i}function H(e,...t){let n=t.length;if(o&&a in e){let r=n>1?t.flat():t[0],i=t.map(t=>new Proxy({get(n){return t.includes(n)?e[n]:void 0},has(n){return t.includes(n)&&n in e},keys(){return t.filter(t=>t in e)}},ke));return i.push(new Proxy({get(t){return r.includes(t)?void 0:e[t]},has(t){return r.includes(t)?!1:t in e},keys(){return Object.keys(e).filter(e=>!r.includes(e))}},ke)),i}let r=[];for(let e=0;e<=n;e++)r[e]={};for(let i of Object.getOwnPropertyNames(e)){let a=n;for(let e=0;e<t.length;e++)if(t[e].includes(i)){a=e;break}let o=Object.getOwnPropertyDescriptor(e,i);!o.get&&!o.set&&o.enumerable&&o.writable&&o.configurable?r[a][i]=o.value:Object.defineProperty(r[a],i,o)}return r}var Me=0;function Ne(){return e.context?e.getNextContextId():`cl-${Me++}`}var Pe=e=>`Stale read from <${e}>.`;function Fe(e){let t=`fallback`in e&&{fallback:()=>e.fallback};return O(Ee(()=>e.each,e.children,t||void 0))}function Ie(e){let t=e.keyed,n=O(()=>e.when,void 0,void 0),r=t?n:O(n,void 0,{equals:(e,t)=>!e==!t});return O(()=>{let i=r();if(i){let a=e.children;return typeof a==`function`&&a.length>0?j(()=>a(t?i:()=>{if(!j(r))throw Pe(`Show`);return n()})):a}return e.fallback},void 0,void 0)}function Le(e){let t=oe(()=>e.children),n=O(()=>{let e=t(),n=Array.isArray(e)?e:[e],r=()=>void 0;for(let e=0;e<n.length;e++){let t=e,i=n[e],a=r,o=O(()=>a()?void 0:i.when,void 0,void 0),s=i.keyed?o:O(o,void 0,{equals:(e,t)=>!e==!t});r=()=>a()||(s()?[t,o,i]:void 0)}return r});return O(()=>{let t=n()();if(!t)return e.fallback;let[r,i,a]=t,o=a.children;return typeof o==`function`&&o.length>0?j(()=>o(a.keyed?i():()=>{if(j(n)()?.[0]!==r)throw Pe(`Match`);return i()})):o},void 0,void 0)}function Re(e){return e}var ze=new Set([`className`,`value`,`readOnly`,`noValidate`,`formNoValidate`,`isMap`,`noModule`,`playsInline`,`adAuctionHeaders`,`allowFullscreen`,`browsingTopics`,`defaultChecked`,`defaultMuted`,`defaultSelected`,`disablePictureInPicture`,`disableRemotePlayback`,`preservesPitch`,`shadowRootClonable`,`shadowRootCustomElementRegistry`,`shadowRootDelegatesFocus`,`shadowRootSerializable`,`sharedStorageWritable`,...`allowfullscreen.async.alpha.autofocus.autoplay.checked.controls.default.disabled.formnovalidate.hidden.indeterminate.inert.ismap.loop.multiple.muted.nomodule.novalidate.open.playsinline.readonly.required.reversed.seamless.selected.adauctionheaders.browsingtopics.credentialless.defaultchecked.defaultmuted.defaultselected.defer.disablepictureinpicture.disableremoteplayback.preservespitch.shadowrootclonable.shadowrootcustomelementregistry.shadowrootdelegatesfocus.shadowrootserializable.sharedstoragewritable`.split(`.`)]),Be=new Set([`innerHTML`,`textContent`,`innerText`,`children`]),Ve=Object.assign(Object.create(null),{className:`class`,htmlFor:`for`}),He=Object.assign(Object.create(null),{class:`className`,novalidate:{$:`noValidate`,FORM:1},formnovalidate:{$:`formNoValidate`,BUTTON:1,INPUT:1},ismap:{$:`isMap`,IMG:1},nomodule:{$:`noModule`,SCRIPT:1},playsinline:{$:`playsInline`,VIDEO:1},readonly:{$:`readOnly`,INPUT:1,TEXTAREA:1},adauctionheaders:{$:`adAuctionHeaders`,IFRAME:1},allowfullscreen:{$:`allowFullscreen`,IFRAME:1},browsingtopics:{$:`browsingTopics`,IMG:1},defaultchecked:{$:`defaultChecked`,INPUT:1},defaultmuted:{$:`defaultMuted`,AUDIO:1,VIDEO:1},defaultselected:{$:`defaultSelected`,OPTION:1},disablepictureinpicture:{$:`disablePictureInPicture`,VIDEO:1},disableremoteplayback:{$:`disableRemotePlayback`,AUDIO:1,VIDEO:1},preservespitch:{$:`preservesPitch`,AUDIO:1,VIDEO:1},shadowrootclonable:{$:`shadowRootClonable`,TEMPLATE:1},shadowrootdelegatesfocus:{$:`shadowRootDelegatesFocus`,TEMPLATE:1},shadowrootserializable:{$:`shadowRootSerializable`,TEMPLATE:1},sharedstoragewritable:{$:`sharedStorageWritable`,IFRAME:1,IMG:1}});function Ue(e,t){let n=He[e];return typeof n==`object`?n[t]?n.$:void 0:n}var We=new Set([`beforeinput`,`click`,`dblclick`,`contextmenu`,`focusin`,`focusout`,`input`,`keydown`,`keyup`,`mousedown`,`mousemove`,`mouseout`,`mouseover`,`mouseup`,`pointerdown`,`pointermove`,`pointerout`,`pointerover`,`pointerup`,`touchend`,`touchmove`,`touchstart`]),Ge=new Set(`altGlyph.altGlyphDef.altGlyphItem.animate.animateColor.animateMotion.animateTransform.circle.clipPath.color-profile.cursor.defs.desc.ellipse.feBlend.feColorMatrix.feComponentTransfer.feComposite.feConvolveMatrix.feDiffuseLighting.feDisplacementMap.feDistantLight.feDropShadow.feFlood.feFuncA.feFuncB.feFuncG.feFuncR.feGaussianBlur.feImage.feMerge.feMergeNode.feMorphology.feOffset.fePointLight.feSpecularLighting.feSpotLight.feTile.feTurbulence.filter.font.font-face.font-face-format.font-face-name.font-face-src.font-face-uri.foreignObject.g.glyph.glyphRef.hkern.image.line.linearGradient.marker.mask.metadata.missing-glyph.mpath.path.pattern.polygon.polyline.radialGradient.rect.set.stop.svg.switch.symbol.text.textPath.tref.tspan.use.view.vkern`.split(`.`)),Ke={xlink:`http://www.w3.org/1999/xlink`,xml:`http://www.w3.org/XML/1998/namespace`},qe=e=>O(()=>e());function Je(e,t,n){let r=n.length,i=t.length,a=r,o=0,s=0,c=t[i-1].nextSibling,l=null;for(;o<i||s<a;){if(t[o]===n[s]){o++,s++;continue}for(;t[i-1]===n[a-1];)i--,a--;if(i===o){let t=a<r?s?n[s-1].nextSibling:n[a-s]:c;for(;s<a;)e.insertBefore(n[s++],t)}else if(a===s)for(;o<i;)(!l||!l.has(t[o]))&&t[o].remove(),o++;else if(t[o]===n[a-1]&&n[s]===t[i-1]){let r=t[--i].nextSibling;e.insertBefore(n[s++],t[o++].nextSibling),e.insertBefore(n[--a],r),t[i]=n[a]}else{if(!l){l=new Map;let e=s;for(;e<a;)l.set(n[e],e++)}let r=l.get(t[o]);if(r!=null)if(s<r&&r<a){let c=o,u=1,d;for(;++c<i&&c<a&&!((d=l.get(t[c]))==null||d!==r+u);)u++;if(u>r-s){let i=t[o];for(;s<r;)e.insertBefore(n[s++],i)}else e.replaceChild(n[s++],t[o++])}else o++;else t[o++].remove()}}}var Ye=`_$DX_DELEGATE`;function Xe(e,t,n,r={}){let i;return C(r=>{i=r,t===document?e():W(t,e(),t.firstChild?null:void 0,n)},r.owner),()=>{i(),t.textContent=``}}function U(e,t,n,r){let i,a=()=>{let t=r?document.createElementNS(`http://www.w3.org/1998/Math/MathML`,`template`):document.createElement(`template`);return t.innerHTML=e,n?t.content.firstChild.firstChild:r?t.firstChild:t.content.firstChild},o=t?()=>j(()=>document.importNode(i||=a(),!0)):()=>(i||=a()).cloneNode(!0);return o.cloneNode=o,o}function Ze(e,t=window.document){let n=t[Ye]||(t[Ye]=new Set);for(let r=0,i=e.length;r<i;r++){let i=e[r];n.has(i)||(n.add(i),t.addEventListener(i,mt))}}function Qe(e,t,n){ut(e)||(n==null?e.removeAttribute(t):e.setAttribute(t,n))}function $e(e,t,n,r){ut(e)||(r==null?e.removeAttributeNS(t,n):e.setAttributeNS(t,n,r))}function et(e,t,n){ut(e)||(n?e.setAttribute(t,``):e.removeAttribute(t))}function tt(e,t){ut(e)||(t==null?e.removeAttribute(`class`):e.className=t)}function nt(e,t,n,r){if(r)Array.isArray(n)?(e[`$$${t}`]=n[0],e[`$$${t}Data`]=n[1]):e[`$$${t}`]=n;else if(Array.isArray(n)){let r=n[0];e.addEventListener(t,n[0]=t=>r.call(e,n[1],t))}else e.addEventListener(t,n,typeof n!=`function`&&n)}function rt(e,t,n={}){let r=Object.keys(t||{}),i=Object.keys(n),a,o;for(a=0,o=i.length;a<o;a++){let r=i[a];!r||r===`undefined`||t[r]||(ft(e,r,!1),delete n[r])}for(a=0,o=r.length;a<o;a++){let i=r[a],o=!!t[i];!i||i===`undefined`||n[i]===o||!o||(ft(e,i,!0),n[i]=o)}return n}function it(e,t,n){if(!t)return n?Qe(e,`style`):t;let r=e.style;if(typeof t==`string`)return r.cssText=t;typeof n==`string`&&(r.cssText=n=void 0),n||={},t||={};let i,a;for(a in n)t[a]??r.removeProperty(a),delete n[a];for(a in t)i=t[a],i!==n[a]&&(r.setProperty(a,i),n[a]=i);return n}function at(e,t,n){n==null?e.style.removeProperty(t):e.style.setProperty(t,n)}function ot(e,t={},n,r){let i={};return r||E(()=>i.children=ht(e,t.children,i.children)),E(()=>typeof t.ref==`function`&&st(t.ref,e)),E(()=>ct(e,t,n,!0,i,!0)),i}function st(e,t,n){return j(()=>e(t,n))}function W(e,t,n,r){if(n!==void 0&&!r&&(r=[]),typeof t!=`function`)return ht(e,t,r,n);E(r=>ht(e,t(),r,n),r)}function ct(e,t,n,r,i={},a=!1){t||={};for(let r in i)if(!(r in t)){if(r===`children`)continue;i[r]=pt(e,r,null,i[r],n,a,t)}for(let o in t){if(o===`children`){r||ht(e,t.children);continue}let s=t[o];i[o]=pt(e,o,s,i[o],n,a,t)}}function lt(t){let n,r;return!ut()||!(n=e.registry.get(r=yt()))?t():(e.completed&&e.completed.add(n),e.registry.delete(r),n)}function ut(t){return!!e.context&&!e.done&&(!t||t.isConnected)}function dt(e){return e.toLowerCase().replace(/-([a-z])/g,(e,t)=>t.toUpperCase())}function ft(e,t,n){let r=t.trim().split(/\s+/);for(let t=0,i=r.length;t<i;t++)e.classList.toggle(r[t],n)}function pt(e,t,n,r,i,a,o){let s,c,l,u,d;if(t===`style`)return it(e,n,r);if(t===`classList`)return rt(e,n,r);if(n===r)return r;if(t===`ref`)a||n(e);else if(t.slice(0,3)===`on:`){let i=t.slice(3);r&&e.removeEventListener(i,r,typeof r!=`function`&&r),n&&e.addEventListener(i,n,typeof n!=`function`&&n)}else if(t.slice(0,10)===`oncapture:`){let i=t.slice(10);r&&e.removeEventListener(i,r,!0),n&&e.addEventListener(i,n,!0)}else if(t.slice(0,2)===`on`){let i=t.slice(2).toLowerCase(),a=We.has(i);if(!a&&r){let t=Array.isArray(r)?r[0]:r;e.removeEventListener(i,t)}(a||n)&&(nt(e,i,n,a),a&&Ze([i]))}else if(t.slice(0,5)===`attr:`)Qe(e,t.slice(5),n);else if(t.slice(0,5)===`bool:`)et(e,t.slice(5),n);else if((d=t.slice(0,5)===`prop:`)||(l=Be.has(t))||!i&&((u=Ue(t,e.tagName))||(c=ze.has(t)))||(s=e.nodeName.includes(`-`)||`is`in o)){if(d)t=t.slice(5),c=!0;else if(ut(e))return n;t===`class`||t===`className`?tt(e,n):s&&!c&&!l?e[dt(t)]=n:e[u||t]=n}else{let r=i&&t.indexOf(`:`)>-1&&Ke[t.split(`:`)[0]];r?$e(e,r,t,n):Qe(e,Ve[t]||t,n)}return n}function mt(t){if(e.registry&&e.events&&e.events.find(([e,n])=>n===t))return;let n=t.target,r=`$$${t.type}`,i=t.target,a=t.currentTarget,o=e=>Object.defineProperty(t,"target",{configurable:!0,value:e}),s=()=>{let e=n[r];if(e&&!n.disabled){let i=n[`${r}Data`];if(i===void 0?e.call(n,t):e.call(n,i,t),t.cancelBubble)return}return n.host&&typeof n.host!=`string`&&!n.host._$host&&n.contains(t.target)&&o(n.host),!0},c=()=>{for(;s()&&(n=n._$host||n.parentNode||n.host););};if(Object.defineProperty(t,"currentTarget",{configurable:!0,get(){return n||document}}),e.registry&&!e.done&&(e.done=_$HY.done=!0),t.composedPath){let e=t.composedPath();o(e[0]);for(let t=0;t<e.length-2&&(n=e[t],s());t++){if(n._$host){n=n._$host,c();break}if(n.parentNode===a)break}}else c();o(i)}function ht(e,t,n,r,i){let a=ut(e);if(a){!n&&(n=[...e.childNodes]);let t=[];for(let e=0;e<n.length;e++){let r=n[e];r.nodeType===8&&r.data.slice(0,2)===`!$`?r.remove():t.push(r)}n=t}for(;typeof n==`function`;)n=n();if(t===n)return n;let o=typeof t,s=r!==void 0;if(e=s&&n[0]&&n[0].parentNode||e,o===`string`||o===`number`){if(a||o===`number`&&(t=t.toString(),t===n))return n;if(s){let i=n[0];i&&i.nodeType===3?i.data!==t&&(i.data=t):i=document.createTextNode(t),n=vt(e,n,r,i)}else n=n!==``&&typeof n==`string`?e.firstChild.data=t:e.textContent=t}else if(t==null||o===`boolean`){if(a)return n;n=vt(e,n,r)}else if(o===`function`)return E(()=>{let i=t();for(;typeof i==`function`;)i=i();n=ht(e,i,n,r)}),()=>n;else if(Array.isArray(t)){let o=[],c=n&&Array.isArray(n);if(gt(o,t,n,i))return E(()=>n=ht(e,o,n,r,!0)),()=>n;if(a){if(!o.length)return n;if(r===void 0)return n=[...e.childNodes];let t=o[0];if(t.parentNode!==e)return n;let i=[t];for(;(t=t.nextSibling)!==r;)i.push(t);return n=i}if(o.length===0){if(n=vt(e,n,r),s)return n}else c?n.length===0?_t(e,o,r):Je(e,n,o):(n&&vt(e),_t(e,o));n=o}else if(t.nodeType){if(a&&t.parentNode)return n=s?[t]:t;if(Array.isArray(n)){if(s)return n=vt(e,n,r,t);vt(e,n,null,t)}else n==null||n===``||!e.firstChild?e.appendChild(t):e.replaceChild(t,e.firstChild);n=t}return n}function gt(e,t,n,r){let i=!1;for(let a=0,o=t.length;a<o;a++){let o=t[a],s=n&&n[e.length],c;if(!(o==null||o===!0||o===!1))if((c=typeof o)==`object`&&o.nodeType)e.push(o);else if(Array.isArray(o))i=gt(e,o,s)||i;else if(c===`function`)if(r){for(;typeof o==`function`;)o=o();i=gt(e,Array.isArray(o)?o:[o],Array.isArray(s)?s:[s])||i}else e.push(o),i=!0;else{let t=String(o);s&&s.nodeType===3&&s.data===t?e.push(s):e.push(document.createTextNode(t))}}return i}function _t(e,t,n=null){for(let r=0,i=t.length;r<i;r++)e.insertBefore(t[r],n)}function vt(e,t,n,r){if(n===void 0)return e.textContent=``;let i=r||document.createTextNode(``);if(t.length){let r=!1;for(let a=t.length-1;a>=0;a--){let o=t[a];if(i!==o){let t=o.parentNode===e;!r&&!a?t?e.replaceChild(i,o):e.insertBefore(i,n):t&&o.remove()}else r=!0}}else e.insertBefore(i,n);return[i]}function yt(){return e.getNextContextId()}var bt=`http://www.w3.org/2000/svg`;function xt(e,t=!1,n=void 0){return t?document.createElementNS(bt,e):document.createElement(e,{is:n})}function St(t){let{useShadow:n}=t,r=document.createTextNode(``),i=()=>t.mount||document.body,a=ee(),o,s=!!e.context;return D(()=>{s&&(ee().user=s=!1),o||=te(a,()=>O(()=>t.children));let e=i();if(e instanceof HTMLHeadElement){let[t,n]=w(!1);C(n=>W(e,()=>t()?n():o(),null)),P(()=>n(!0))}else{let i=xt(t.isSVG?`g`:`div`,t.isSVG),a=n&&i.attachShadow?i.attachShadow({mode:`open`}):i;Object.defineProperty(i,"_$host",{get(){return r.parentNode},configurable:!0}),W(a,o),e.appendChild(i),t.ref&&t.ref(i),P(()=>e.removeChild(i))}},void 0,{render:!s}),r}function Ct(t,n){let r=O(t);return O(()=>{let t=r();switch(typeof t){case`function`:return j(()=>t(n));case`string`:let r=Ge.has(t),i=e.context?lt():xt(t,r,j(()=>n.is));return ot(i,n,r),i}})}function wt(e){let[,t]=H(e,[`component`]);return Ct(()=>e.component,t)}var Tt=!1,Et=e=>e!=null,Dt=e=>e.filter(Et);function Ot(e){return(...t)=>{for(let n of e)n&&n(...t)}}var G=e=>typeof e==`function`&&!e.length?e():e,kt=e=>Array.isArray(e)?e:e?[e]:[];function At(e,...t){return typeof e==`function`?e(...t):e}var jt=Tt?e=>ee()?P(e):e:P;function Mt(e,t,n,r){let i=e.length,a=t.length,o=0;if(!a){for(;o<i;o++)n(e[o]);return}if(!i){for(;o<a;o++)r(t[o]);return}for(;o<a&&t[o]===e[o];o++);let s,c;t=t.slice(o),e=e.slice(o);for(s of t)e.includes(s)||r(s);for(c of e)t.includes(c)||n(c)}function Nt(e,t,n,r){return e.addEventListener(t,n,r),jt(e.removeEventListener.bind(e,t,n,r))}function Pt(e,t,n,r){let i=()=>{kt(G(e)).forEach(e=>{e&&kt(G(t)).forEach(t=>Nt(e,t,n,r))})};typeof e==`function`?D(i):E(i)}var Ft=Symbol(`fallback`);function It(e){for(let t of e)t.dispose()}function Lt(e,t,n,r={}){let i=new Map;return P(()=>It(i.values())),()=>{let n=e()||[];return n[s],j(()=>{if(!n.length)return It(i.values()),i.clear(),r.fallback?[C(e=>(i.set(Ft,{dispose:e}),r.fallback()))]:[];let e=Array(n.length),o=i.get(Ft);if(!i.size||o){o?.dispose(),i.delete(Ft);for(let r=0;r<n.length;r++){let i=n[r],o=t(i,r);a(e,i,r,o)}return e}let s=new Set(i.keys());for(let r=0;r<n.length;r++){let o=n[r],c=t(o,r);s.delete(c);let l=i.get(c);l?(e[r]=l.mapped,l.setIndex?.(r),l.setItem(()=>o)):a(e,o,r,c)}for(let e of s)i.get(e)?.dispose(),i.delete(e);return e})};function a(e,t,r,a){C(o=>{let[s,c]=w(t),l={setItem:c,dispose:o};if(n.length>1){let[e,t]=w(r);l.setIndex=t,l.mapped=n(s,e)}else l.mapped=n(s);i.set(a,l),e[r]=l.mapped})}}function Rt(e){let{by:t}=e;return O(Lt(()=>e.each,typeof t==`function`?t:e=>e[t],e.children,`fallback`in e?{fallback:()=>e.fallback}:void 0))}var zt=/((?:--)?(?:\w+-?)+)\s*:\s*([^;]*)/g;function Bt(e){let t={},n;for(;n=zt.exec(e);)t[n[1]]=n[2];return t}function Vt(e,t){if(typeof e==`string`){if(typeof t==`string`)return`${e};${t}`;e=Bt(e)}else typeof t==`string`&&(t=Bt(t));return{...e,...t}}function Ht(...e){return Ot(e)}function Ut(e,t,n=-1){return n in e?[...e.slice(0,n),t,...e.slice(n)]:[...e,t]}function Wt(e,t){let n=[...e],r=n.indexOf(t);return r!==-1&&n.splice(r,1),n}function Gt(e){return typeof e==`number`}function Kt(e){return Object.prototype.toString.call(e)===`[object String]`}function qt(e){return typeof e==`function`}function Jt(e){return t=>`${e()}-${t}`}function Yt(e,t){return e?e===t||e.contains(t):!1}function Xt(e,t=!1){let{activeElement:n}=Qt(e);if(!n?.nodeName)return null;if($t(n)&&n.contentDocument)return Xt(n.contentDocument.body,t);if(t){let e=n.getAttribute(`aria-activedescendant`);if(e){let t=Qt(n).getElementById(e);if(t)return t}}return n}function Zt(e){return Qt(e).defaultView||window}function Qt(e){return e?e.ownerDocument||e:document}function $t(e){return e.tagName===`IFRAME`}var en=(e=>(e.Escape=`Escape`,e.Enter=`Enter`,e.Tab=`Tab`,e.Space=` `,e.ArrowDown=`ArrowDown`,e.ArrowLeft=`ArrowLeft`,e.ArrowRight=`ArrowRight`,e.ArrowUp=`ArrowUp`,e.End=`End`,e.Home=`Home`,e.PageDown=`PageDown`,e.PageUp=`PageUp`,e))(en||{});function tn(e){return typeof window>`u`||window.navigator==null?!1:window.navigator.userAgentData?.brands.some(t=>e.test(t.brand))||e.test(window.navigator.userAgent)}function nn(e){return typeof window<`u`&&window.navigator!=null?e.test(window.navigator.userAgentData?.platform||window.navigator.platform):!1}function rn(){return nn(/^Mac/i)}function an(){return nn(/^iPhone/i)}function on(){return nn(/^iPad/i)||rn()&&navigator.maxTouchPoints>1}function sn(){return an()||on()}function cn(){return rn()||sn()}function ln(){return tn(/AppleWebKit/i)&&!un()}function un(){return tn(/Chrome/i)}function dn(e,t){return t&&(qt(t)?t(e):t[0](t[1],e)),e?.defaultPrevented}function K(e){return t=>{for(let n of e)dn(t,n)}}function fn(e){return rn()?e.metaKey&&!e.ctrlKey:e.ctrlKey&&!e.metaKey}function pn(e){if(e)if(hn())e.focus({preventScroll:!0});else{let t=gn(e);e.focus(),_n(t)}}var mn=null;function hn(){if(mn==null){mn=!1;try{document.createElement(`div`).focus({get preventScroll(){return mn=!0,!0}})}catch{}}return mn}function gn(e){let t=e.parentNode,n=[],r=document.scrollingElement||document.documentElement;for(;t instanceof HTMLElement&&t!==r;)(t.offsetHeight<t.scrollHeight||t.offsetWidth<t.scrollWidth)&&n.push({element:t,scrollTop:t.scrollTop,scrollLeft:t.scrollLeft}),t=t.parentNode;return r instanceof HTMLElement&&n.push({element:r,scrollTop:r.scrollTop,scrollLeft:r.scrollLeft}),n}function _n(e){for(let{element:t,scrollTop:n,scrollLeft:r}of e)t.scrollTop=n,t.scrollLeft=r}var vn=[`input:not([type='hidden']):not([disabled])`,`select:not([disabled])`,`textarea:not([disabled])`,`button:not([disabled])`,`a[href]`,`area[href]`,`[tabindex]`,`iframe`,`object`,`embed`,`audio[controls]`,`video[controls]`,`[contenteditable]:not([contenteditable='false'])`],yn=[...vn,`[tabindex]:not([tabindex="-1"]):not([disabled])`],bn=`${vn.join(`:not([hidden]),`)},[tabindex]:not([disabled]):not([hidden])`,xn=yn.join(`:not([hidden]):not([tabindex="-1"]),`);function Sn(e,t){let n=Array.from(e.querySelectorAll(bn)).filter(Cn);return t&&Cn(e)&&n.unshift(e),n.forEach((e,t)=>{if($t(e)&&e.contentDocument){let r=e.contentDocument.body,i=Sn(r,!1);n.splice(t,1,...i)}}),n}function Cn(e){return wn(e)&&!Tn(e)}function wn(e){return e.matches(bn)&&En(e)}function Tn(e){return Number.parseInt(e.getAttribute(`tabindex`)||`0`,10)<0}function En(e,t){return e.nodeName!==`#comment`&&Dn(e)&&On(e,t)&&(!e.parentElement||En(e.parentElement,e))}function Dn(e){if(!(e instanceof HTMLElement)&&!(e instanceof SVGElement))return!1;let{display:t,visibility:n}=e.style,r=t!==`none`&&n!==`hidden`&&n!==`collapse`;if(r){if(!e.ownerDocument.defaultView)return r;let{getComputedStyle:t}=e.ownerDocument.defaultView,{display:n,visibility:i}=t(e);r=n!==`none`&&i!==`hidden`&&i!==`collapse`}return r}function On(e,t){return!e.hasAttribute(`hidden`)&&(e.nodeName===`DETAILS`&&t&&t.nodeName!==`SUMMARY`?e.hasAttribute(`open`):!0)}function kn(e,t){return t.some(t=>t.contains(e))}function An(e,t,n){let r=t?.tabbable?xn:bn,i=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT,{acceptNode(e){return t?.from?.contains(e)?NodeFilter.FILTER_REJECT:e.matches(r)&&En(e)&&(!n||kn(e,n))&&(!t?.accept||t.accept(e))?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_SKIP}});return t?.from&&(i.currentNode=t.from),i}function jn(e){let t=e;for(;t&&!Mn(t);)t=t.parentElement;return t||document.scrollingElement||document.documentElement}function Mn(e){let t=window.getComputedStyle(e);return/(auto|scroll)/.test(t.overflow+t.overflowX+t.overflowY)}function Nn(){}function Pn(e,t){let[n,r]=e,i=!1,a=t.length;for(let e=a,o=0,s=e-1;o<e;s=o++){let[a,c]=t[o],[l,u]=t[s],[,d]=t[s===0?e-1:s-1]||[0,0],f=(c-u)*(n-a)-(a-l)*(r-c);if(u<c){if(r>=u&&r<c){if(f===0)return!0;f>0&&(r===u?r>d&&(i=!i):i=!i)}}else if(c<u){if(r>c&&r<=u){if(f===0)return!0;f<0&&(r===u?r<d&&(i=!i):i=!i)}}else if(r===c&&(n>=l&&n<=a||n>=a&&n<=l))return!0}return i}function q(e,t){return V(e,t)}var Fn=new Map,In=new Set;function Ln(){if(typeof window>`u`||document.body===null)return;let e=e=>{if(!e.target)return;let n=Fn.get(e.target);n||(n=new Set,Fn.set(e.target,n),e.target.addEventListener(`transitioncancel`,t)),n.add(e.propertyName)},t=e=>{if(!e.target)return;let n=Fn.get(e.target);if(n&&(n.delete(e.propertyName),n.size===0&&(e.target.removeEventListener(`transitioncancel`,t),Fn.delete(e.target)),Fn.size===0)){for(let e of In)e();In.clear()}};document.body.addEventListener(`transitionrun`,e),document.body.addEventListener(`transitionend`,t)}typeof document<`u`&&(document.readyState===`loading`?document.addEventListener(`DOMContentLoaded`,Ln):Ln());function Rn(e,t){let n=zn(e,t,`left`),r=zn(e,t,`top`),i=t.offsetWidth,a=t.offsetHeight,o=e.scrollLeft,s=e.scrollTop,c=o+e.offsetWidth,l=s+e.offsetHeight;n<=o?o=n:n+i>c&&(o+=n+i-c),r<=s?s=r:r+a>l&&(s+=r+a-l),e.scrollLeft=o,e.scrollTop=s}function zn(e,t,n){let r=n===`left`?`offsetLeft`:`offsetTop`,i=0;for(;t.offsetParent&&(i+=t[r],t.offsetParent!==e);){if(t.offsetParent.contains(e)){i-=e[r];break}t=t.offsetParent}return i}function Bn(e,t){if(document.contains(e)){let n=document.scrollingElement||document.documentElement;if(window.getComputedStyle(n).overflow!==`hidden`){let{left:n,top:r}=e.getBoundingClientRect();e?.scrollIntoView?.({block:`nearest`});let{left:i,top:a}=e.getBoundingClientRect();(Math.abs(n-i)>1||Math.abs(r-a)>1)&&(t?.containingElement?.scrollIntoView?.({block:`center`,inline:`center`}),e.scrollIntoView?.({block:`nearest`}))}else{let t=jn(e);for(;e&&t&&e!==n&&t!==n;)Rn(t,e),e=t,t=jn(e)}}}var Vn={border:`0`,clip:`rect(0 0 0 0)`,"clip-path":`inset(50%)`,height:`1px`,margin:`0 -1px -1px 0`,overflow:`hidden`,padding:`0`,position:`absolute`,width:`1px`,"white-space":`nowrap`};function Hn(e,t){let[n,r]=w(Un(t?.()));return D(()=>{r(e()?.tagName.toLowerCase()||Un(t?.()))}),n}function Un(e){return Kt(e)?e:void 0}function Wn(e){let[t,n]=H(e,[`as`]);if(!t.as)throw Error("[kobalte]: Polymorphic is missing the required `as` prop.");return B(wt,V(n,{get component(){return t.as}}))}var Gn=Object.defineProperty,Kn=(e,t)=>{for(var n in t)Gn(e,n,{get:t[n],enumerable:!0})};Kn({},{Button:()=>Xn,Root:()=>Yn});var qn=[`button`,`color`,`file`,`image`,`reset`,`submit`];function Jn(e){let t=e.tagName.toLowerCase();return t===`button`?!0:t===`input`&&e.type?qn.indexOf(e.type)!==-1:!1}function Yn(e){let t,[n,r]=H(q({type:`button`},e),[`ref`,`type`,`disabled`]),i=Hn(()=>t,()=>`button`),a=O(()=>{let e=i();return e==null?!1:Jn({tagName:e,type:n.type})}),o=O(()=>i()===`input`),s=O(()=>i()===`a`&&t?.getAttribute(`href`)!=null);return B(Wn,V({as:`button`,ref(e){var r=Ht(e=>t=e,n.ref);typeof r==`function`&&r(e)},get type(){return qe(()=>!!(a()||o()))()?n.type:void 0},get role(){return!a()&&!s()?`button`:void 0},get tabIndex(){return!a()&&!s()&&!n.disabled?0:void 0},get disabled(){return qe(()=>!!(a()||o()))()?n.disabled:void 0},get"aria-disabled"(){return!a()&&!o()&&n.disabled?!0:void 0},get"data-disabled"(){return n.disabled?``:void 0}},r))}var Xn=Yn;function Zn(e){let[t,n]=H(e,[`variant`,`size`,`class`,`children`]);return B(Xn,V({type:`button`},n,{get class(){return`br-button ${t.class??``}`},get"data-variant"(){return t.variant??`secondary`},get"data-size"(){return t.size??`normal`},get children(){return t.children}}))}var Qn=U(`<svg viewBox="0 0 24 24"fill=none stroke=currentColor stroke-linecap=round stroke-linejoin=round aria-hidden=true>`),$n=U(`<svg><path></svg>`,!1,!0,!1),er={plus:[`M12 5v14M5 12h14`],minus:[`M5 12h14`],arrow:[`M5 12h14m-5-5 5 5-5 5`],up:[`M12 19V5m-5 5 5-5 5 5`],chevron:[`m8 10 4 4 4-4`],left:[`m14 7-5 5 5 5`],right:[`m10 7 5 5-5 5`],close:[`m6 6 12 12M6 18 18 6`],check:[`m5 12 4 4L19 6`],search:[`M20 20l-5-5`,`M10.5 3a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15Z`],grid:[`M4 4h6v6H4zM14 4h6v6h-6zM4 14h6v6H4zM14 14h6v6h-6z`],expandHorizontal:[`M3 5v14M21 5v14M8 8l-4 4 4 4m8-8 4 4-4 4M4 12h16`],collapseHorizontal:[`M3 5v14M21 5v14M4 12h6m-3-3 3 3-3 3m13-3h-6m3-3-3 3 3 3`],layers:[`m12 3 9 5-9 5-9-5 9-5ZM3 12l9 5 9-5M3 16l9 5 9-5`],sliders:[`M5 3v6m0 4v8M12 3v12m0 4v2M19 3v2m0 4v12M2 9h6m1 6h6m1-10h6`],moon:[`M20 13a8.5 8.5 0 0 1-9-9 8.5 8.5 0 1 0 9 9Z`],sun:[`M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8ZM12 2v2m0 16v2M2 12h2m16 0h2M5 5l1.5 1.5m11 11L19 19M19 5l-1.5 1.5m-11 11L5 19`],orbit:[`M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z`,`M19.5 4.5c2.5 2.5 1.2 8-3 12s-9.5 5.5-12 3-1.2-8 3-12 9.5-5.5 12-3Z`],spark:[`m12 3 2.5 6.5L21 12l-6.5 2.5L12 21l-2.5-6.5L3 12l6.5-2.5L12 3Z`],command:[`M8 8h8v8H8zM8 8V5a3 3 0 1 0-3 3h3Zm8 0h3a3 3 0 1 0-3-3v3ZM8 16H5a3 3 0 1 0 3 3v-3Zm8 0v3a3 3 0 1 0 3-3h-3Z`],more:[`M4 12h.01M12 12h.01M20 12h.01`],star:[`m12 3 2.8 5.7 6.2.9-4.5 4.4 1 6.2-5.5-2.9-5.5 2.9 1-6.2L3 9.6l6.2-.9L12 3Z`],copy:[`M9 8h10v13H9zM15 8V3H4v13h5`],download:[`M12 3v12m-4-4 4 4 4-4M5 16v5h14v-5`],reset:[`M4 9a8 8 0 1 1 0 7M4 3v6h6`],bell:[`M5 16h14l-2-3V9a5 5 0 0 0-10 0v4l-2 3Zm5 4h4`],lock:[`M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3`],file:[`M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6`],folder:[`M3 6h7l2 3h9v11H3z`],link:[`m9 15 6-6M7 14l-1 1a3.5 3.5 0 0 0 5 5l3-3a3.5 3.5 0 0 0 0-5M17 10l1-1a3.5 3.5 0 0 0-5-5l-3 3a3.5 3.5 0 0 0 0 5`],thumbsUp:[`M7 10v11H3V10h4Zm0 0 5-8h1a2 2 0 0 1 2 2v5h4a2 2 0 0 1 2 2l-2 8a2 2 0 0 1-2 2H7`],thumbsDown:[`M7 14V3H3v11h4Zm0 0 5 8h1a2 2 0 0 0 2-2v-5h4a2 2 0 0 0 2-2l-2-8a2 2 0 0 0-2-2H7`],message:[`M4 4h16v12H9l-5 4V4Z`],code:[`m8 6-6 6 6 6m8-12 6 6-6 6m-3-14-2 16`],globe:[`M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM3 12h18M12 3c5 5 5 13 0 18-5-5-5-13 0-18Z`],cpu:[`M6 6h12v12H6zM9 9h6v6H9zM9 2v4m6-4v4M9 18v4m6-4v4M2 9h4m-4 6h4M18 9h4m-4 6h4`],stop:[`M7 7h10v10H7z`],play:[`m8 5 11 7-11 7V5Z`],info:[`M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18ZM12 11v6m0-10v.01`],edit:[`m16 4 4 4M3 21l5-1L21 7a2.8 2.8 0 0 0-4-4L4 16l-1 5Z`],trash:[`M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7`],eye:[`M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12ZM12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6Z`]};function tr(e){return(()=>{var t=Qn();return W(t,B(Fe,{get each(){return er[e.name]},children:e=>(()=>{var t=$n();return Qe(t,`d`,e),t})()})),E(n=>{var r=`br-icon ${e.class??``}`,i=e.name===`more`?3.5:1.5;return r!==n.e&&Qe(t,`class`,n.e=r),i!==n.t&&Qe(t,`stroke-width`,n.t=i),n},{e:void 0,t:void 0}),t})()}var nr=`data-kb-top-layer`,rr,ir=!1,ar=[];function or(e){return ar.findIndex(t=>t.node===e)}function sr(e){return ar[or(e)]}function cr(e){return ar.length>0&&ar[ar.length-1].node===e}function lr(){return ar.filter(e=>e.isPointerBlocking)}function ur(){return[...lr()].slice(-1)[0]}function dr(){return lr().length>0}function fr(e){let t=or(ur()?.node);return or(e)<t}function pr(e){ar.push(e)}function mr(e){let t=or(e);t<0||ar.splice(t,1)}function hr(){for(let{node:e}of ar)e.style.pointerEvents=fr(e)?`none`:`auto`}function gr(e){if(dr()&&!ir){let t=Qt(e);rr=document.body.style.pointerEvents,t.body.style.pointerEvents=`none`,ir=!0}}function _r(e){if(dr())return;let t=Qt(e);t.body.style.pointerEvents=rr,t.body.style.length===0&&t.body.removeAttribute(`style`),ir=!1}var vr={layers:ar,isTopMostLayer:cr,hasPointerBlockingLayer:dr,isBelowPointerBlockingLayer:fr,addLayer:pr,removeLayer:mr,indexOf:or,find:sr,assignPointerEventToLayers:hr,disableBodyPointerEvents:gr,restoreBodyPointerEvents:_r};function yr(e){return t=>(e(t),()=>e(void 0))}var br=e=>typeof e==`function`?e():e,xr=e=>{let t=O(()=>{let t=br(e.element);if(t)return getComputedStyle(t)}),n=()=>t()?.animationName??`none`,[r,i]=w(br(e.show)?`present`:`hidden`),a=t=>{i(t),e.onStateChange?.(t)},o=`none`;return D(r=>{let i=br(e.show);return j(()=>{if(r===i)return i;let e=o,s=n();i?a(`present`):s===`none`||t()?.display===`none`?a(`hidden`):a(r===!0&&e!==s?`hiding`:`hidden`)}),i},br(e.show)),D(()=>{let t=br(e.element);if(!t)return;let i=e=>{e.target===t&&(o=n())},s=e=>{let i=n().includes(e.animationName);e.target===t&&i&&r()===`hiding`&&a(`hidden`)};t.addEventListener(`animationstart`,i),t.addEventListener(`animationcancel`,s),t.addEventListener(`animationend`,s),P(()=>{t.removeEventListener(`animationstart`,i),t.removeEventListener(`animationcancel`,s),t.removeEventListener(`animationend`,s)})}),{present:()=>r()===`present`||r()===`hiding`,state:r}};function Sr(e){let t=e.startIndex??0,n=e.startLevel??0,r=[],i=t=>{if(t==null)return``;let n=e.getKey??`key`,r=Kt(n)?t[n]:n(t);return r==null?``:String(r)},a=t=>{if(t==null)return``;let n=e.getTextValue??`textValue`,r=Kt(n)?t[n]:n(t);return r==null?``:String(r)},o=t=>{if(t==null)return!1;let n=e.getDisabled??`disabled`;return(Kt(n)?t[n]:n(t))??!1},s=t=>{if(t!=null)return Kt(e.getSectionChildren)?t[e.getSectionChildren]:e.getSectionChildren?.(t)};for(let c of e.dataSource){if(Kt(c)||Gt(c)){r.push({type:`item`,rawValue:c,key:String(c),textValue:String(c),disabled:o(c),level:n,index:t}),t++;continue}if(s(c)!=null){r.push({type:`section`,rawValue:c,key:``,textValue:``,disabled:!1,level:n,index:t}),t++;let i=s(c)??[];if(i.length>0){let a=Sr({dataSource:i,getKey:e.getKey,getTextValue:e.getTextValue,getDisabled:e.getDisabled,getSectionChildren:e.getSectionChildren,startIndex:t,startLevel:n+1});r.push(...a),t+=a.length}}else r.push({type:`item`,rawValue:c,key:i(c),textValue:a(c),disabled:o(c),level:n,index:t}),t++}return r}function Cr(e,t=[]){return O(()=>{let n=Sr({dataSource:G(e.dataSource),getKey:G(e.getKey),getTextValue:G(e.getTextValue),getDisabled:G(e.getDisabled),getSectionChildren:G(e.getSectionChildren)});for(let e=0;e<t.length;e++)t[e]();return e.factory(n)})}var wr=new Set([`Avst`,`Arab`,`Armi`,`Syrc`,`Samr`,`Mand`,`Thaa`,`Mend`,`Nkoo`,`Adlm`,`Rohg`,`Hebr`]),Tr=new Set([`ae`,`ar`,`arc`,`bcc`,`bqi`,`ckb`,`dv`,`fa`,`glk`,`he`,`ku`,`mzn`,`nqo`,`pnb`,`ps`,`sd`,`ug`,`ur`,`yi`]);function Er(e){if(Intl.Locale){let t=new Intl.Locale(e).maximize().script??``;return wr.has(t)}let t=e.split(`-`)[0];return Tr.has(t)}function Dr(e){return Er(e)?`rtl`:`ltr`}function Or(){let e=typeof navigator<`u`&&(navigator.language||navigator.userLanguage)||`en-US`;try{Intl.DateTimeFormat.supportedLocalesOf([e])}catch{e=`en-US`}return{locale:e,direction:Dr(e)}}var kr=Or(),Ar=new Set;function jr(){kr=Or();for(let e of Ar)e(kr)}function Mr(){let[e,t]=w(kr),n=O(()=>e());return N(()=>{Ar.size===0&&window.addEventListener(`languagechange`,jr),Ar.add(t),P(()=>{Ar.delete(t),Ar.size===0&&window.removeEventListener(`languagechange`,jr)})}),{locale:()=>n().locale,direction:()=>n().direction}}var Nr=ae();function Pr(){let e=Mr();return F(Nr)||e}var Fr=new Map;function Ir(e){let{locale:t}=Pr(),n=O(()=>t()+(e?Object.entries(e).sort((e,t)=>e[0]<t[0]?-1:1).join():``));return O(()=>{let r=n(),i;return Fr.has(r)&&(i=Fr.get(r)),i||(i=new Intl.Collator(t(),e),Fr.set(r,i)),i})}function Lr(e){let[t,n]=w(e.defaultValue?.()),r=O(()=>e.value?.()!==void 0),i=O(()=>r()?e.value?.():t());return[i,t=>{j(()=>{let a=At(t,i());return Object.is(a,i())||(r()||n(a),e.onChange?.(a)),a})}]}function Rr(e){let[t,n]=Lr(e);return[()=>t()??!1,n]}function zr(e){let[t,n]=Lr(e);return[()=>t()??[],n]}var Br=class e extends Set{anchorKey;currentKey;constructor(t,n,r){super(t),t instanceof e?(this.anchorKey=n||t.anchorKey,this.currentKey=r||t.currentKey):(this.anchorKey=n,this.currentKey=r)}};function Vr(e){let[t,n]=Lr(e);return[()=>t()??new Br,n]}function Hr(e){return cn()?e.altKey:e.ctrlKey}function Ur(e){return rn()?e.metaKey:e.ctrlKey}function Wr(e){return new Br(e)}function Gr(e,t){if(e.size!==t.size)return!1;for(let n of e)if(!t.has(n))return!1;return!0}function Kr(e){let t=q({selectionMode:`none`,selectionBehavior:`toggle`},e),[n,r]=w(!1),[i,a]=w(),[o,s]=Vr({value:O(()=>{let e=G(t.selectedKeys);return e==null?e:Wr(e)}),defaultValue:O(()=>{let e=G(t.defaultSelectedKeys);return e==null?new Br:Wr(e)}),onChange:e=>t.onSelectionChange?.(e)}),[c,l]=w(G(t.selectionBehavior));return D(()=>{let e=o();G(t.selectionBehavior)===`replace`&&c()===`toggle`&&typeof e==`object`&&e.size===0&&l(`replace`)}),D(()=>{l(G(t.selectionBehavior)??`toggle`)}),{selectionMode:()=>G(t.selectionMode),disallowEmptySelection:()=>G(t.disallowEmptySelection)??!1,selectionBehavior:c,setSelectionBehavior:l,isFocused:n,setFocused:r,focusedKey:i,setFocusedKey:a,selectedKeys:o,setSelectedKeys:e=>{(G(t.allowDuplicateSelectionEvents)||!Gr(e,o()))&&s(e)}}}function qr(e){let[t,n]=w(``),[r,i]=w(-1);return{typeSelectHandlers:{onKeyDown:a=>{if(G(e.isDisabled))return;let o=G(e.keyboardDelegate),s=G(e.selectionManager);if(!o.getKeyForSearch)return;let c=Jr(a.key);if(!c||a.ctrlKey||a.metaKey)return;c===` `&&t().trim().length>0&&(a.preventDefault(),a.stopPropagation());let l=n(e=>e+c),u=o.getKeyForSearch(l,s.focusedKey())??o.getKeyForSearch(l);u==null&&Yr(l)&&(l=l[0],u=o.getKeyForSearch(l,s.focusedKey())??o.getKeyForSearch(l)),u!=null&&(s.setFocusedKey(u),e.onTypeSelect?.(u)),clearTimeout(r()),i(window.setTimeout(()=>n(``),500))}}}}function Jr(e){return e.length===1||!/^[A-Z]/i.test(e)?e:``}function Yr(e){return e.split(``).every(t=>t===e[0])}function Xr(e,t,n){let r=V({selectOnFocus:()=>G(e.selectionManager).selectionBehavior()===`replace`},e),i=()=>n?.()??t(),{direction:a}=Pr(),o={top:0,left:0};Pt(()=>G(r.isVirtualized)?void 0:i(),`scroll`,()=>{let e=i();e&&(o={top:e.scrollTop,left:e.scrollLeft})});let{typeSelectHandlers:s}=qr({isDisabled:()=>G(r.disallowTypeAhead),keyboardDelegate:()=>G(r.keyboardDelegate),selectionManager:()=>G(r.selectionManager)}),c=()=>G(r.orientation)??`vertical`,l=e=>{dn(e,s.onKeyDown),e.altKey&&e.key===`Tab`&&e.preventDefault();let n=t();if(!n?.contains(e.target))return;let i=G(r.selectionManager),o=G(r.selectOnFocus),l=t=>{t!=null&&(i.setFocusedKey(t),e.shiftKey&&i.selectionMode()===`multiple`?i.extendSelection(t):o&&!Hr(e)&&i.replaceSelection(t))},u=G(r.keyboardDelegate),d=G(r.shouldFocusWrap),f=i.focusedKey();switch(e.key){case c()===`vertical`?`ArrowDown`:`ArrowRight`:if(u.getKeyBelow){e.preventDefault();let t;t=f==null?u.getFirstKey?.():u.getKeyBelow(f),t==null&&d&&(t=u.getFirstKey?.(f)),l(t)}break;case c()===`vertical`?`ArrowUp`:`ArrowLeft`:if(u.getKeyAbove){e.preventDefault();let t;t=f==null?u.getLastKey?.():u.getKeyAbove(f),t==null&&d&&(t=u.getLastKey?.(f)),l(t)}break;case c()===`vertical`?`ArrowLeft`:`ArrowUp`:if(u.getKeyLeftOf){e.preventDefault();let t=a()===`rtl`,n;n=f==null?t?u.getFirstKey?.():u.getLastKey?.():u.getKeyLeftOf(f),l(n)}break;case c()===`vertical`?`ArrowRight`:`ArrowDown`:if(u.getKeyRightOf){e.preventDefault();let t=a()===`rtl`,n;n=f==null?t?u.getLastKey?.():u.getFirstKey?.():u.getKeyRightOf(f),l(n)}break;case`Home`:if(u.getFirstKey){e.preventDefault();let t=u.getFirstKey(f,Ur(e));t!=null&&(i.setFocusedKey(t),Ur(e)&&e.shiftKey&&i.selectionMode()===`multiple`?i.extendSelection(t):o&&i.replaceSelection(t))}break;case`End`:if(u.getLastKey){e.preventDefault();let t=u.getLastKey(f,Ur(e));t!=null&&(i.setFocusedKey(t),Ur(e)&&e.shiftKey&&i.selectionMode()===`multiple`?i.extendSelection(t):o&&i.replaceSelection(t))}break;case`PageDown`:u.getKeyPageBelow&&f!=null&&(e.preventDefault(),l(u.getKeyPageBelow(f)));break;case`PageUp`:u.getKeyPageAbove&&f!=null&&(e.preventDefault(),l(u.getKeyPageAbove(f)));break;case`a`:Ur(e)&&i.selectionMode()===`multiple`&&G(r.disallowSelectAll)!==!0&&(e.preventDefault(),i.selectAll());break;case`Escape`:!e.defaultPrevented&&!G(r.disallowEmptySelection)&&(e.preventDefault(),i.clearSelection());break;case`Tab`:if(!G(r.allowsTabNavigation)){if(e.shiftKey)n.focus();else{let e=An(n,{tabbable:!0}),t,r;do r=e.lastChild(),r&&(t=r);while(r);t&&!t.contains(document.activeElement)&&pn(t)}break}}},u=e=>{let t=G(r.selectionManager),n=G(r.keyboardDelegate),a=G(r.selectOnFocus);if(t.isFocused()){e.currentTarget.contains(e.target)||t.setFocused(!1);return}if(e.currentTarget.contains(e.target)){if(t.setFocused(!0),t.focusedKey()==null){let r=e=>{e!=null&&(t.setFocusedKey(e),a&&t.replaceSelection(e))},i=e.relatedTarget;i&&e.currentTarget.compareDocumentPosition(i)&Node.DOCUMENT_POSITION_FOLLOWING?r(t.lastSelectedKey()??n.getLastKey?.()):r(t.firstSelectedKey()??n.getFirstKey?.())}else if(!G(r.isVirtualized)){let e=i();if(e){e.scrollTop=o.top,e.scrollLeft=o.left;let n=e.querySelector(`[data-key="${t.focusedKey()}"]`);n&&(pn(n),Rn(e,n))}}}},d=e=>{let t=G(r.selectionManager);e.currentTarget.contains(e.relatedTarget)||t.setFocused(!1)},f=e=>{i()===e.target&&e.preventDefault()},p=()=>{let e=G(r.autoFocus);if(!e)return;let n=G(r.selectionManager),i=G(r.keyboardDelegate),a;e===`first`&&(a=i.getFirstKey?.()),e===`last`&&(a=i.getLastKey?.());let o=n.selectedKeys();o.size&&(a=o.values().next().value),n.setFocused(!0),n.setFocusedKey(a);let s=t();s&&a==null&&!G(r.shouldUseVirtualFocus)&&pn(s)};return N(()=>{r.deferAutoFocus?setTimeout(p,0):p()}),D(M([i,()=>G(r.isVirtualized),()=>G(r.selectionManager).focusedKey()],e=>{let[t,n,i]=e;if(n)i&&r.scrollToKey?.(i);else if(i&&t){let e=t.querySelector(`[data-key="${i}"]`);e&&Rn(t,e)}})),{tabIndex:O(()=>{if(!G(r.shouldUseVirtualFocus))return G(r.selectionManager).focusedKey()==null?0:-1}),onKeyDown:l,onMouseDown:f,onFocusIn:u,onFocusOut:d}}function Zr(e,t){let n=()=>G(e.selectionManager),r=()=>G(e.key),i=()=>G(e.shouldUseVirtualFocus),a=e=>{n().selectionMode()!==`none`&&(n().selectionMode()===`single`?n().isSelected(r())&&!n().disallowEmptySelection()?n().toggleSelection(r()):n().replaceSelection(r()):e?.shiftKey?n().extendSelection(r()):n().selectionBehavior()===`toggle`||Ur(e)||`pointerType`in e&&e.pointerType===`touch`?n().toggleSelection(r()):n().replaceSelection(r()))},o=()=>n().isSelected(r()),s=()=>G(e.disabled)||n().isDisabled(r()),c=()=>!s()&&n().canSelectItem(r()),l=null,u=t=>{c()&&(l=t.pointerType,t.pointerType===`mouse`&&t.button===0&&!G(e.shouldSelectOnPressUp)&&a(t))},d=t=>{c()&&t.pointerType===`mouse`&&t.button===0&&G(e.shouldSelectOnPressUp)&&G(e.allowsDifferentPressOrigin)&&a(t)},f=t=>{c()&&(G(e.shouldSelectOnPressUp)&&!G(e.allowsDifferentPressOrigin)||l!==`mouse`)&&a(t)},p=e=>{!c()||![`Enter`,` `].includes(e.key)||(Hr(e)?n().toggleSelection(r()):a(e))},m=e=>{s()&&e.preventDefault()},h=e=>{let a=t();i()||s()||!a||e.target===a&&n().setFocusedKey(r())},g=O(()=>{if(!(i()||s()))return r()===n().focusedKey()?0:-1}),_=O(()=>G(e.virtualized)?void 0:r());return D(M([t,r,i,()=>n().focusedKey(),()=>n().isFocused()],([t,n,r,i,a])=>{t&&n===i&&a&&!r&&document.activeElement!==t&&(e.focus?e.focus():pn(t))})),{isSelected:o,isDisabled:s,allowsSelection:c,tabIndex:g,dataKey:_,onPointerDown:u,onPointerUp:d,onClick:f,onKeyDown:p,onMouseDown:m,onFocus:h}}var Qr=class{collection;state;constructor(e,t){this.collection=e,this.state=t}selectionMode(){return this.state.selectionMode()}disallowEmptySelection(){return this.state.disallowEmptySelection()}selectionBehavior(){return this.state.selectionBehavior()}setSelectionBehavior(e){this.state.setSelectionBehavior(e)}isFocused(){return this.state.isFocused()}setFocused(e){this.state.setFocused(e)}focusedKey(){return this.state.focusedKey()}setFocusedKey(e){(e==null||this.collection().getItem(e))&&this.state.setFocusedKey(e)}selectedKeys(){return this.state.selectedKeys()}isSelected(e){if(this.state.selectionMode()===`none`)return!1;let t=this.getKey(e);return t==null?!1:this.state.selectedKeys().has(t)}isEmpty(){return this.state.selectedKeys().size===0}isSelectAll(){if(this.isEmpty())return!1;let e=this.state.selectedKeys();return this.getAllSelectableKeys().every(t=>e.has(t))}firstSelectedKey(){let e;for(let t of this.state.selectedKeys()){let n=this.collection().getItem(t),r=n?.index!=null&&e?.index!=null&&n.index<e.index;(!e||r)&&(e=n)}return e?.key}lastSelectedKey(){let e;for(let t of this.state.selectedKeys()){let n=this.collection().getItem(t),r=n?.index!=null&&e?.index!=null&&n.index>e.index;(!e||r)&&(e=n)}return e?.key}extendSelection(e){if(this.selectionMode()===`none`)return;if(this.selectionMode()===`single`){this.replaceSelection(e);return}let t=this.getKey(e);if(t==null)return;let n=this.state.selectedKeys(),r=n.anchorKey||t,i=new Br(n,r,t);for(let e of this.getKeyRange(r,n.currentKey||t))i.delete(e);for(let e of this.getKeyRange(t,r))this.canSelectItem(e)&&i.add(e);this.state.setSelectedKeys(i)}getKeyRange(e,t){let n=this.collection().getItem(e),r=this.collection().getItem(t);return n&&r?n.index!=null&&r.index!=null&&n.index<=r.index?this.getKeyRangeInternal(e,t):this.getKeyRangeInternal(t,e):[]}getKeyRangeInternal(e,t){let n=[],r=e;for(;r!=null;){let e=this.collection().getItem(r);if(e&&e.type===`item`&&n.push(r),r===t)return n;r=this.collection().getKeyAfter(r)}return[]}getKey(e){let t=this.collection().getItem(e);return t?!t||t.type!==`item`?null:t.key:e}toggleSelection(e){if(this.selectionMode()===`none`)return;if(this.selectionMode()===`single`&&!this.isSelected(e)){this.replaceSelection(e);return}let t=this.getKey(e);if(t==null)return;let n=new Br(this.state.selectedKeys());n.has(t)?n.delete(t):this.canSelectItem(t)&&(n.add(t),n.anchorKey=t,n.currentKey=t),!(this.disallowEmptySelection()&&n.size===0)&&this.state.setSelectedKeys(n)}replaceSelection(e){if(this.selectionMode()===`none`)return;let t=this.getKey(e);if(t==null)return;let n=this.canSelectItem(t)?new Br([t],t,t):new Br;this.state.setSelectedKeys(n)}setSelectedKeys(e){if(this.selectionMode()===`none`)return;let t=new Br;for(let n of e){let e=this.getKey(n);if(e!=null&&(t.add(e),this.selectionMode()===`single`))break}this.state.setSelectedKeys(t)}selectAll(){this.selectionMode()===`multiple`&&this.state.setSelectedKeys(new Set(this.getAllSelectableKeys()))}clearSelection(){let e=this.state.selectedKeys();!this.disallowEmptySelection()&&e.size>0&&this.state.setSelectedKeys(new Br)}toggleSelectAll(){this.isSelectAll()?this.clearSelection():this.selectAll()}select(e,t){this.selectionMode()!==`none`&&(this.selectionMode()===`single`?this.isSelected(e)&&!this.disallowEmptySelection()?this.toggleSelection(e):this.replaceSelection(e):this.selectionBehavior()===`toggle`||t&&t.pointerType===`touch`?this.toggleSelection(e):this.replaceSelection(e))}isSelectionEqual(e){if(e===this.state.selectedKeys())return!0;let t=this.selectedKeys();if(e.size!==t.size)return!1;for(let n of e)if(!t.has(n))return!1;for(let n of t)if(!e.has(n))return!1;return!0}canSelectItem(e){if(this.state.selectionMode()===`none`)return!1;let t=this.collection().getItem(e);return t!=null&&!t.disabled}isDisabled(e){let t=this.collection().getItem(e);return!t||t.disabled}getAllSelectableKeys(){let e=[];return(t=>{for(;t!=null;){if(this.canSelectItem(t)){let n=this.collection().getItem(t);if(!n)continue;n.type===`item`&&e.push(t)}t=this.collection().getKeyAfter(t)}})(this.collection().getFirstKey()),e}},$r=class{keyMap=new Map;iterable;firstKey;lastKey;constructor(e){this.iterable=e;for(let t of e)this.keyMap.set(t.key,t);if(this.keyMap.size===0)return;let t,n=0;for(let[e,r]of this.keyMap)t?(t.nextKey=e,r.prevKey=t.key):(this.firstKey=e,r.prevKey=void 0),r.type===`item`&&(r.index=n++),t=r,t.nextKey=void 0;this.lastKey=t.key}*[Symbol.iterator](){yield*this.iterable}getSize(){return this.keyMap.size}getKeys(){return this.keyMap.keys()}getKeyBefore(e){return this.keyMap.get(e)?.prevKey}getKeyAfter(e){return this.keyMap.get(e)?.nextKey}getFirstKey(){return this.firstKey}getLastKey(){return this.lastKey}getItem(e){return this.keyMap.get(e)}at(e){let t=[...this.getKeys()];return this.getItem(t[e])}};function ei(e){let t=Kr(e),n=Cr({dataSource:()=>G(e.dataSource),getKey:()=>G(e.getKey),getTextValue:()=>G(e.getTextValue),getDisabled:()=>G(e.getDisabled),getSectionChildren:()=>G(e.getSectionChildren),factory:t=>e.filter?new $r(e.filter(t)):new $r(t)},[()=>e.filter]),r=new Qr(n,t);return T(()=>{let e=t.focusedKey();e!=null&&!n().getItem(e)&&t.setFocusedKey(void 0)}),{collection:n,selectionManager:()=>r}}var ti=[`id`,`name`,`validationState`,`required`,`disabled`,`readOnly`];function ni(e){let t=q({id:`form-control-${Ne()}`},e),[n,r]=w(),[i,a]=w(),[o,s]=w(),[c,l]=w();return{formControlContext:{name:()=>G(t.name)??G(t.id),dataset:O(()=>({"data-valid":G(t.validationState)===`valid`?``:void 0,"data-invalid":G(t.validationState)===`invalid`?``:void 0,"data-required":G(t.required)?``:void 0,"data-disabled":G(t.disabled)?``:void 0,"data-readonly":G(t.readOnly)?``:void 0})),validationState:()=>G(t.validationState),isRequired:()=>G(t.required),isDisabled:()=>G(t.disabled),isReadOnly:()=>G(t.readOnly),labelId:n,fieldId:i,descriptionId:o,errorMessageId:c,getAriaLabelledBy:(e,t,r)=>{let i=r!=null||n()!=null;return[r,n(),i&&t!=null?e:void 0].filter(Boolean).join(` `)||void 0},getAriaDescribedBy:e=>[o(),c(),e].filter(Boolean).join(` `)||void 0,generateId:Jt(()=>G(t.id)),registerLabel:yr(r),registerField:yr(a),registerDescription:yr(s),registerErrorMessage:yr(l)}}}var ri=ae();function ii(){let e=F(ri);if(e===void 0)throw Error("[kobalte]: `useFormControlContext` must be used within a `FormControlContext.Provider` component");return e}function ai(e){let t=ii(),n=q({id:t.generateId(`description`)},e);return D(()=>P(t.registerDescription(n.id))),B(Wn,V({as:`div`},()=>t.dataset(),n))}var oi=U(`<option>`),si=U(`<div aria-hidden=true><input type=text style=font-size:16px><select tabindex=-1><option>`);function ci(e){let t,[n,r]=H(e,[`ref`,`onChange`,`collection`,`selectionManager`,`isOpen`,`isMultiple`,`isVirtualized`,`focusTrigger`]),i=ii(),[a,o]=w(!1),s=e=>{let t=n.collection.getItem(e);return B(Ie,{get when(){return t?.type===`item`},get children(){var r=oi();return r.value=e,W(r,()=>t?.textValue),E(()=>r.selected=n.selectionManager.isSelected(e)),r}})};return D(M(()=>n.selectionManager.selectedKeys(),(e,n)=>{n&&Gr(e,n)||(o(!0),t?.dispatchEvent(new Event(`input`,{bubbles:!0,cancelable:!0})),t?.dispatchEvent(new Event(`change`,{bubbles:!0,cancelable:!0})))},{defer:!0})),(()=>{var e=si(),c=e.firstChild,l=c.nextSibling;l.firstChild,c.addEventListener(`focus`,()=>n.focusTrigger()),l.addEventListener(`change`,e=>{dn(e,n.onChange),a()||n.selectionManager.setSelectedKeys(new Set([e.target.value])),o(!1)});var u=Ht(e=>t=e,n.ref);return typeof u==`function`&&st(u,l),ot(l,V({get multiple(){return n.isMultiple},get name(){return i.name()},get required(){return i.isRequired()},get disabled(){return i.isDisabled()},get size(){return n.collection.getSize()},get value(){return n.selectionManager.firstSelectedKey()??``}},r),!1,!0),W(l,B(Ie,{get when(){return n.isVirtualized},get fallback(){return B(Fe,{get each(){return[...n.collection.getKeys()]},children:s})},get children(){return B(Fe,{get each(){return[...n.selectionManager.selectedKeys()]},children:s})}}),null),E(t=>{var r=Vn,a=n.selectionManager.isFocused()||n.isOpen?-1:0,o=i.isRequired(),s=i.isDisabled(),l=i.isReadOnly();return t.e=it(e,r,t.e),a!==t.t&&Qe(c,`tabindex`,t.t=a),o!==t.a&&(c.required=t.a=o),s!==t.o&&(c.disabled=t.o=s),l!==t.i&&(c.readOnly=t.i=l),t},{e:void 0,t:void 0,a:void 0,o:void 0,i:void 0}),e})()}var li=new WeakMap;function ui(e){let t=li.get(e);if(t!=null)return t;t=0;for(let n of e)n.type===`item`&&t++;return li.set(e,t),t}var di=class{collection;ref;collator;constructor(e,t,n){this.collection=e,this.ref=t,this.collator=n}getKeyBelow(e){let t=this.collection().getKeyAfter(e);for(;t!=null;){let e=this.collection().getItem(t);if(e&&e.type===`item`&&!e.disabled)return t;t=this.collection().getKeyAfter(t)}}getKeyAbove(e){let t=this.collection().getKeyBefore(e);for(;t!=null;){let e=this.collection().getItem(t);if(e&&e.type===`item`&&!e.disabled)return t;t=this.collection().getKeyBefore(t)}}getFirstKey(){let e=this.collection().getFirstKey();for(;e!=null;){let t=this.collection().getItem(e);if(t&&t.type===`item`&&!t.disabled)return e;e=this.collection().getKeyAfter(e)}}getLastKey(){let e=this.collection().getLastKey();for(;e!=null;){let t=this.collection().getItem(e);if(t&&t.type===`item`&&!t.disabled)return e;e=this.collection().getKeyBefore(e)}}getItem(e){return this.ref?.()?.querySelector(`[data-key="${e}"]`)??null}getKeyPageAbove(e){let t=this.ref?.(),n=this.getItem(e);if(!t||!n)return;let r=Math.max(0,n.offsetTop+n.offsetHeight-t.offsetHeight),i=e;for(;i&&n&&n.offsetTop>r;)i=this.getKeyAbove(i),n=i==null?null:this.getItem(i);return i}getKeyPageBelow(e){let t=this.ref?.(),n=this.getItem(e);if(!t||!n)return;let r=Math.min(t.scrollHeight,n.offsetTop-n.offsetHeight+t.offsetHeight),i=e;for(;i&&n&&n.offsetTop<r;)i=this.getKeyBelow(i),n=i==null?null:this.getItem(i);return i}getKeyForSearch(e,t){let n=this.collator?.();if(!n)return;let r=t==null?this.getFirstKey():this.getKeyBelow(t);for(;r!=null;){let t=this.collection().getItem(r);if(t){let i=t.textValue.slice(0,e.length);if(t.textValue&&n.compare(i,e)===0)return r}r=this.getKeyBelow(r)}}};function fi(e,t,n){let r=Ir({usage:`search`,sensitivity:`base`});return Xr({selectionManager:()=>G(e.selectionManager),keyboardDelegate:O(()=>G(e.keyboardDelegate)||new di(e.collection,t,r)),autoFocus:()=>G(e.autoFocus),deferAutoFocus:()=>G(e.deferAutoFocus),shouldFocusWrap:()=>G(e.shouldFocusWrap),disallowEmptySelection:()=>G(e.disallowEmptySelection),selectOnFocus:()=>G(e.selectOnFocus),disallowTypeAhead:()=>G(e.disallowTypeAhead),shouldUseVirtualFocus:()=>G(e.shouldUseVirtualFocus),allowsTabNavigation:()=>G(e.allowsTabNavigation),isVirtualized:()=>G(e.isVirtualized),scrollToKey:t=>G(e.scrollToKey)?.(t),orientation:()=>G(e.orientation)},t,n)}Kn({},{Item:()=>_i,ItemDescription:()=>vi,ItemIndicator:()=>yi,ItemLabel:()=>bi,Listbox:()=>Ci,Root:()=>xi,Section:()=>Si,useListboxContext:()=>mi});var pi=ae();function mi(){let e=F(pi);if(e===void 0)throw Error("[kobalte]: `useListboxContext` must be used within a `Listbox` component");return e}var hi=ae();function gi(){let e=F(hi);if(e===void 0)throw Error("[kobalte]: `useListboxItemContext` must be used within a `Listbox.Item` component");return e}function _i(e){let t,n=mi(),[r,i]=H(q({id:`${n.generateId(`item`)}-${Ne()}`},e),[`ref`,`item`,`aria-label`,`aria-labelledby`,`aria-describedby`,`onPointerMove`,`onPointerDown`,`onPointerUp`,`onClick`,`onKeyDown`,`onMouseDown`,`onFocus`]),[a,o]=w(),[s,c]=w(),l=()=>n.listState().selectionManager(),u=()=>l().focusedKey()===r.item.key,d=Zr({key:()=>r.item.key,selectionManager:l,shouldSelectOnPressUp:n.shouldSelectOnPressUp,allowsDifferentPressOrigin:()=>n.shouldSelectOnPressUp()&&n.shouldFocusOnHover(),shouldUseVirtualFocus:n.shouldUseVirtualFocus,disabled:()=>r.item.disabled},()=>t),f=()=>{if(l().selectionMode()!==`none`)return d.isSelected()},p=O(()=>!(rn()&&ln())),m=()=>p()?r[`aria-label`]:void 0,h=()=>p()?a():void 0,g=()=>p()?s():void 0,_=()=>{if(!n.isVirtualized())return;let e=n.listState().collection().getItem(r.item.key)?.index;return e==null?void 0:e+1},v=()=>{if(n.isVirtualized())return ui(n.listState().collection())},y=e=>{dn(e,r.onPointerMove),e.pointerType===`mouse`&&!d.isDisabled()&&n.shouldFocusOnHover()&&(pn(e.currentTarget),l().setFocused(!0),l().setFocusedKey(r.item.key))},b=O(()=>({"data-disabled":d.isDisabled()?``:void 0,"data-selected":d.isSelected()?``:void 0,"data-highlighted":u()?``:void 0})),x={isSelected:d.isSelected,dataset:b,generateId:Jt(()=>i.id),registerLabelId:yr(o),registerDescriptionId:yr(c)};return B(hi.Provider,{value:x,get children(){return B(Wn,V({as:`li`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)},role:`option`,get tabIndex(){return d.tabIndex()},get"aria-disabled"(){return d.isDisabled()},get"aria-selected"(){return f()},get"aria-label"(){return m()},get"aria-labelledby"(){return h()},get"aria-describedby"(){return g()},get"aria-posinset"(){return _()},get"aria-setsize"(){return v()},get"data-key"(){return d.dataKey()},get onPointerDown(){return K([r.onPointerDown,d.onPointerDown])},get onPointerUp(){return K([r.onPointerUp,d.onPointerUp])},get onClick(){return K([r.onClick,d.onClick])},get onKeyDown(){return K([r.onKeyDown,d.onKeyDown])},get onMouseDown(){return K([r.onMouseDown,d.onMouseDown])},get onFocus(){return K([r.onFocus,d.onFocus])},onPointerMove:y},b,i))}})}function vi(e){let t=gi(),n=q({id:t.generateId(`description`)},e);return D(()=>P(t.registerDescriptionId(n.id))),B(Wn,V({as:`div`},()=>t.dataset(),n))}function yi(e){let t=gi(),[n,r]=H(q({id:t.generateId(`indicator`)},e),[`forceMount`]);return B(Ie,{get when(){return n.forceMount||t.isSelected()},get children(){return B(Wn,V({as:`div`,"aria-hidden":`true`},()=>t.dataset(),r))}})}function bi(e){let t=gi(),n=q({id:t.generateId(`label`)},e);return D(()=>P(t.registerLabelId(n.id))),B(Wn,V({as:`div`},()=>t.dataset(),n))}function xi(e){let t,n=q({id:`listbox-${Ne()}`,selectionMode:`single`,virtualized:!1},e),[r,i]=H(n,`ref.children.renderItem.renderSection.value.defaultValue.onChange.options.optionValue.optionTextValue.optionDisabled.optionGroupChildren.state.keyboardDelegate.autoFocus.selectionMode.shouldFocusWrap.shouldUseVirtualFocus.shouldSelectOnPressUp.shouldFocusOnHover.allowDuplicateSelectionEvents.disallowEmptySelection.selectionBehavior.selectOnFocus.disallowTypeAhead.allowsTabNavigation.virtualized.scrollToItem.scrollRef.onKeyDown.onMouseDown.onFocusIn.onFocusOut`.split(`.`)),a=O(()=>r.state?r.state:ei({selectedKeys:()=>r.value,defaultSelectedKeys:()=>r.defaultValue,onSelectionChange:r.onChange,allowDuplicateSelectionEvents:()=>G(r.allowDuplicateSelectionEvents),disallowEmptySelection:()=>G(r.disallowEmptySelection),selectionBehavior:()=>G(r.selectionBehavior),selectionMode:()=>G(r.selectionMode),dataSource:()=>r.options??[],getKey:()=>r.optionValue,getTextValue:()=>r.optionTextValue,getDisabled:()=>r.optionDisabled,getSectionChildren:()=>r.optionGroupChildren})),o=fi({selectionManager:()=>a().selectionManager(),collection:()=>a().collection(),autoFocus:()=>G(r.autoFocus),shouldFocusWrap:()=>G(r.shouldFocusWrap),keyboardDelegate:()=>r.keyboardDelegate,disallowEmptySelection:()=>G(r.disallowEmptySelection),selectOnFocus:()=>G(r.selectOnFocus),disallowTypeAhead:()=>G(r.disallowTypeAhead),shouldUseVirtualFocus:()=>G(r.shouldUseVirtualFocus),allowsTabNavigation:()=>G(r.allowsTabNavigation),isVirtualized:()=>r.virtualized,scrollToKey:()=>r.scrollToItem},()=>t,()=>r.scrollRef?.()),s={listState:a,generateId:Jt(()=>i.id),shouldUseVirtualFocus:()=>n.shouldUseVirtualFocus,shouldSelectOnPressUp:()=>n.shouldSelectOnPressUp,shouldFocusOnHover:()=>n.shouldFocusOnHover,isVirtualized:()=>r.virtualized};return B(pi.Provider,{value:s,get children(){return B(Wn,V({as:`ul`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)},role:`listbox`,get tabIndex(){return o.tabIndex()},get"aria-multiselectable"(){return a().selectionManager().selectionMode()===`multiple`?!0:void 0},get onKeyDown(){return K([r.onKeyDown,o.onKeyDown])},get onMouseDown(){return K([r.onMouseDown,o.onMouseDown])},get onFocusIn(){return K([r.onFocusIn,o.onFocusIn])},get onFocusOut(){return K([r.onFocusOut,o.onFocusOut])}},i,{get children(){return B(Ie,{get when(){return!r.virtualized},get fallback(){return r.children?.(a().collection)},get children(){return B(Rt,{get each(){return[...a().collection()]},by:`key`,children:e=>B(Le,{get children(){return[B(Re,{get when(){return e().type===`section`},get children(){return r.renderSection?.(e())}}),B(Re,{get when(){return e().type===`item`},get children(){return r.renderItem?.(e())}})]}})})}})}}))}})}function Si(e){return B(Wn,V({as:`li`,role:`presentation`},e))}var Ci=Object.assign(xi,{Item:_i,ItemDescription:vi,ItemIndicator:yi,ItemLabel:bi,Section:Si}),wi=[`top`,`right`,`bottom`,`left`],Ti=Math.min,Ei=Math.max,Di=Math.round,Oi=Math.floor,ki=e=>({x:e,y:e}),Ai={left:`right`,right:`left`,bottom:`top`,top:`bottom`};function ji(e,t,n){return Ei(e,Ti(t,n))}function Mi(e,t){return typeof e==`function`?e(t):e}function Ni(e){return e.split(`-`)[0]}function Pi(e){return e.split(`-`)[1]}function Fi(e){return e===`x`?`y`:`x`}function Ii(e){return e===`y`?`height`:`width`}function Li(e){let t=e[0];return t===`t`||t===`b`?`y`:`x`}function Ri(e){return Fi(Li(e))}function zi(e,t,n){n===void 0&&(n=!1);let r=Pi(e),i=Ri(e),a=Ii(i),o=i===`x`?r===(n?`end`:`start`)?`right`:`left`:r===`start`?`bottom`:`top`;return t.reference[a]>t.floating[a]&&(o=Ji(o)),[o,Ji(o)]}function Bi(e){let t=Ji(e);return[Vi(e),t,Vi(t)]}function Vi(e){return e.includes(`start`)?e.replace(`start`,`end`):e.replace(`end`,`start`)}var Hi=[`left`,`right`],Ui=[`right`,`left`],Wi=[`top`,`bottom`],Gi=[`bottom`,`top`];function Ki(e,t,n){switch(e){case`top`:case`bottom`:return n?t?Ui:Hi:t?Hi:Ui;case`left`:case`right`:return t?Wi:Gi;default:return[]}}function qi(e,t,n,r){let i=Pi(e),a=Ki(Ni(e),n===`start`,r);return i&&(a=a.map(e=>e+`-`+i),t&&(a=a.concat(a.map(Vi)))),a}function Ji(e){let t=Ni(e);return Ai[t]+e.slice(t.length)}function Yi(e){return{top:e.top??0,right:e.right??0,bottom:e.bottom??0,left:e.left??0}}function Xi(e){return typeof e==`number`?{top:e,right:e,bottom:e,left:e}:Yi(e)}function Zi(e){let{x:t,y:n,width:r,height:i}=e;return{width:r,height:i,top:n,left:t,right:t+r,bottom:n+i,x:t,y:n}}function Qi(e,t,n){let{reference:r,floating:i}=e,a=Li(t),o=Ri(t),s=Ii(o),c=Ni(t),l=a===`y`,u=r.x+r.width/2-i.width/2,d=r.y+r.height/2-i.height/2,f=r[s]/2-i[s]/2,p;switch(c){case`top`:p={x:u,y:r.y-i.height};break;case`bottom`:p={x:u,y:r.y+r.height};break;case`right`:p={x:r.x+r.width,y:d};break;case`left`:p={x:r.x-i.width,y:d};break;default:p={x:r.x,y:r.y}}let m=Pi(t);return m&&(p[o]+=f*(m===`end`?1:-1)*(n&&l?-1:1)),p}async function $i(e,t){t===void 0&&(t={});let{x:n,y:r,platform:i,rects:a,elements:o,strategy:s}=e,{boundary:c=`clippingAncestors`,rootBoundary:l=`viewport`,elementContext:u=`floating`,altBoundary:d=!1,padding:f=0}=Mi(t,e),p=Xi(f),m=o[d?u===`floating`?`reference`:`floating`:u],h=Zi(await i.getClippingRect({element:await(i.isElement==null?void 0:i.isElement(m))??!0?m:m.contextElement||await(i.getDocumentElement==null?void 0:i.getDocumentElement(o.floating)),boundary:c,rootBoundary:l,strategy:s})),g=u===`floating`?{x:n,y:r,width:a.floating.width,height:a.floating.height}:a.reference,_=await(i.getOffsetParent==null?void 0:i.getOffsetParent(o.floating)),v=await(i.isElement==null?void 0:i.isElement(_))&&await(i.getScale==null?void 0:i.getScale(_))||{x:1,y:1},y=Zi(i.convertOffsetParentRelativeRectToViewportRelativeRect?await i.convertOffsetParentRelativeRectToViewportRelativeRect({elements:o,rect:g,offsetParent:_,strategy:s}):g);return{top:(h.top-y.top+p.top)/v.y,bottom:(y.bottom-h.bottom+p.bottom)/v.y,left:(h.left-y.left+p.left)/v.x,right:(y.right-h.right+p.right)/v.x}}var ea=50,ta=async(e,t,n)=>{let{placement:r=`bottom`,strategy:i=`absolute`,middleware:a=[],platform:o}=n,s=o.detectOverflow?o:{...o,detectOverflow:$i},c=await(o.isRTL==null?void 0:o.isRTL(t)),l=await o.getElementRects({reference:e,floating:t,strategy:i}),{x:u,y:d}=Qi(l,r,c),f=r,p=0,m={};for(let n=0;n<a.length;n++){let h=a[n];if(!h)continue;let{name:g,fn:_}=h,{x:v,y,data:b,reset:x}=await _({x:u,y:d,initialPlacement:r,placement:f,strategy:i,middlewareData:m,rects:l,platform:s,elements:{reference:e,floating:t}});u=v??u,d=y??d,m[g]={...m[g],...b},x&&p<ea&&(p++,typeof x==`object`&&(x.placement&&(f=x.placement),x.rects&&(l=x.rects===!0?await o.getElementRects({reference:e,floating:t,strategy:i}):x.rects),{x:u,y:d}=Qi(l,f,c)),n=-1)}return{x:u,y:d,placement:f,strategy:i,middlewareData:m}},na=e=>({name:`arrow`,options:e,async fn(t){let{x:n,y:r,placement:i,rects:a,platform:o,elements:s,middlewareData:c}=t,{element:l,padding:u=0}=Mi(e,t)||{};if(l==null)return{};let d=Xi(u),f={x:n,y:r},p=Ri(i),m=Ii(p),h=await o.getDimensions(l),g=p===`y`,_=g?`top`:`left`,v=g?`bottom`:`right`,y=g?`clientHeight`:`clientWidth`,b=a.reference[m]+a.reference[p]-f[p]-a.floating[m],x=f[p]-a.reference[p],S=await(o.getOffsetParent==null?void 0:o.getOffsetParent(l)),C=S?S[y]:0;(!C||!await(o.isElement==null?void 0:o.isElement(S)))&&(C=s.floating[y]||a.floating[m]);let w=b/2-x/2,T=C/2-h[m]/2-1,E=Ti(d[_],T),D=Ti(d[v],T),O=C-h[m]-D,k=C/2-h[m]/2+w,A=ji(E,k,O),j=!c.arrow&&Pi(i)!=null&&k!==A&&a.reference[m]/2-(k<E?E:D)-h[m]/2<0,M=j?k<E?k-E:k-O:0;return{[p]:f[p]+M,data:{[p]:A,centerOffset:k-A-M,...j&&{alignmentOffset:M}},reset:j}}}),ra=function(e){return e===void 0&&(e={}),{name:`flip`,options:e,async fn(t){var n;let{placement:r,middlewareData:i,rects:a,initialPlacement:o,platform:s,elements:c}=t,{mainAxis:l=!0,crossAxis:u=!0,fallbackPlacements:d,fallbackStrategy:f=`bestFit`,fallbackAxisSideDirection:p=`none`,flipAlignment:m=!0,...h}=Mi(e,t);if((n=i.arrow)!=null&&n.alignmentOffset)return{};let g=Ni(r),_=Li(o),v=Ni(o)===o,y=await(s.isRTL==null?void 0:s.isRTL(c.floating)),b=d||(v||!m?[Ji(o)]:Bi(o)),x=p!==`none`;!d&&x&&b.push(...qi(o,m,p,y));let S=[o,...b],C=await s.detectOverflow(t,h),w=[],T=i.flip?.overflows||[];if(l&&w.push(C[g]),u){let e=zi(r,a,y);w.push(C[e[0]],C[e[1]])}if(T=[...T,{placement:r,overflows:w}],!w.every(e=>e<=0)){let e=(i.flip?.index||0)+1,t=S[e];if(t&&(!(u===`alignment`&&_!==Li(t))||T.every(e=>Li(e.placement)===_?e.overflows[0]>0:!0)))return{data:{index:e,overflows:T},reset:{placement:t}};let n=T.filter(e=>e.overflows[0]<=0).sort((e,t)=>e.overflows[1]-t.overflows[1])[0]?.placement;if(!n)switch(f){case`bestFit`:{let e=T.filter(e=>{if(x){let t=Li(e.placement);return t===_||t===`y`}return!0}).map(e=>[e.placement,e.overflows.filter(e=>e>0).reduce((e,t)=>e+t,0)]).sort((e,t)=>e[1]-t[1])[0]?.[0];e&&(n=e);break}case`initialPlacement`:n=o;break}if(r!==n)return{reset:{placement:n}}}return{}}}};function ia(e,t){return{top:e.top-t.height,right:e.right-t.width,bottom:e.bottom-t.height,left:e.left-t.width}}function aa(e){return wi.some(t=>e[t]>=0)}var oa=function(e){return e===void 0&&(e={}),{name:`hide`,options:e,async fn(t){let{rects:n,platform:r}=t,{strategy:i=`referenceHidden`,...a}=Mi(e,t);switch(i){case`referenceHidden`:{let e=ia(await r.detectOverflow(t,{...a,elementContext:`reference`}),n.reference);return{data:{referenceHiddenOffsets:e,referenceHidden:aa(e)}}}case`escaped`:{let e=ia(await r.detectOverflow(t,{...a,altBoundary:!0}),n.floating);return{data:{escapedOffsets:e,escaped:aa(e)}}}default:return{}}}}},sa=new Set([`left`,`top`]);async function ca(e,t){let{placement:n,platform:r,elements:i}=e,a=await(r.isRTL==null?void 0:r.isRTL(i.floating)),o=Ni(n),s=Pi(n),c=Li(n)===`y`,l=sa.has(o)?-1:1,u=a&&c?-1:1,d=Mi(t,e),{mainAxis:f,crossAxis:p,alignmentAxis:m}=typeof d==`number`?{mainAxis:d,crossAxis:0,alignmentAxis:null}:{mainAxis:d.mainAxis||0,crossAxis:d.crossAxis||0,alignmentAxis:d.alignmentAxis};return s&&typeof m==`number`&&(p=s===`end`?m*-1:m),c?{x:p*u,y:f*l}:{x:f*l,y:p*u}}var la=function(e){return e===void 0&&(e=0),{name:`offset`,options:e,async fn(t){var n;let{x:r,y:i,placement:a,middlewareData:o}=t,s=await ca(t,e);return a===o.offset?.placement&&(n=o.arrow)!=null&&n.alignmentOffset?{}:{x:r+s.x,y:i+s.y,data:{...s,placement:a}}}}},ua=function(e){return e===void 0&&(e={}),{name:`shift`,options:e,async fn(t){let{x:n,y:r,placement:i,platform:a}=t,{mainAxis:o=!0,crossAxis:s=!1,limiter:c={fn:e=>{let{x:t,y:n}=e;return{x:t,y:n}}},...l}=Mi(e,t),u={x:n,y:r},d=await a.detectOverflow(t,l),f=Li(i),p=Fi(f),m=u[p],h=u[f],g=(e,t)=>ji(t+d[e===`y`?`top`:`left`],t,t-d[e===`y`?`bottom`:`right`]);o&&(m=g(p,m)),s&&(h=g(f,h));let _=c.fn({...t,[p]:m,[f]:h});return{..._,data:{x:_.x-n,y:_.y-r,enabled:{[p]:o,[f]:s}}}}}},da=function(e){return e===void 0&&(e={}),{name:`size`,options:e,async fn(t){let{placement:n,rects:r,platform:i,elements:a}=t,{apply:o=()=>{},...s}=Mi(e,t),c=await i.detectOverflow(t,s),l=Ni(n),u=Pi(n),d=Li(n)===`y`,{width:f,height:p}=r.floating,m,h;l===`top`||l===`bottom`?(m=l,h=u===(await(i.isRTL==null?void 0:i.isRTL(a.floating))?`start`:`end`)?`left`:`right`):(h=l,m=u===`end`?`top`:`bottom`);let g=p-c.top-c.bottom,_=f-c.left-c.right,v=Ti(p-c[m],g),y=Ti(f-c[h],_),b=t.middlewareData.shift,x=!b,S=v,C=y;b!=null&&b.enabled.x&&(C=_),b!=null&&b.enabled.y&&(S=g),x&&!u&&(d?C=f-2*Ei(c.left,c.right):S=p-2*Ei(c.top,c.bottom)),await o({...t,availableWidth:C,availableHeight:S});let w=await i.getDimensions(a.floating);return f!==w.width||p!==w.height?{reset:{rects:!0}}:{}}}};function fa(){return typeof window<`u`}function pa(e){return ga(e)?(e.nodeName||``).toLowerCase():`#document`}function ma(e){var t;return(e==null||(t=e.ownerDocument)==null?void 0:t.defaultView)||window}function ha(e){return((ga(e)?e.ownerDocument:e.document)||window.document)?.documentElement}function ga(e){return fa()?e instanceof Node||e instanceof ma(e).Node:!1}function _a(e){return fa()?e instanceof Element||e instanceof ma(e).Element:!1}function va(e){return fa()?e instanceof HTMLElement||e instanceof ma(e).HTMLElement:!1}function ya(e){return!fa()||typeof ShadowRoot>`u`?!1:e instanceof ShadowRoot||e instanceof ma(e).ShadowRoot}function ba(e){let{overflow:t,overflowX:n,overflowY:r,display:i}=ja(e);return/auto|scroll|overlay|hidden|clip/.test(t+r+n)&&i!==`inline`&&i!==`contents`}function xa(e){return/^(table|td|th)$/.test(pa(e))}function Sa(e){try{if(e.matches(`:popover-open`))return!0}catch{}try{return e.matches(`:modal`)}catch{return!1}}var Ca=/transform|translate|scale|rotate|perspective|filter/,wa=/paint|layout|strict|content/,Ta=e=>!!e&&e!==`none`,Ea;function Da(e){let t=_a(e)?ja(e):e;return Ta(t.transform)||Ta(t.translate)||Ta(t.scale)||Ta(t.rotate)||Ta(t.perspective)||!ka()&&(Ta(t.backdropFilter)||Ta(t.filter))||Ca.test(t.willChange||``)||wa.test(t.contain||``)}function Oa(e){let t=Na(e);for(;va(t)&&!Aa(t);){if(Da(t))return t;if(Sa(t))return null;t=Na(t)}return null}function ka(){return Ea??=typeof CSS<`u`&&CSS.supports&&CSS.supports(`-webkit-backdrop-filter`,`none`),Ea}function Aa(e){return/^(html|body|#document)$/.test(pa(e))}function ja(e){return ma(e).getComputedStyle(e)}function Ma(e){return _a(e)?{scrollLeft:e.scrollLeft,scrollTop:e.scrollTop}:{scrollLeft:e.scrollX,scrollTop:e.scrollY}}function Na(e){if(pa(e)===`html`)return e;let t=e.assignedSlot||e.parentNode||ya(e)&&e.host||ha(e);return ya(t)?t.host:t}function Pa(e){let t=Na(e);return Aa(t)?(e.ownerDocument||e).body:va(t)&&ba(t)?t:Pa(t)}function Fa(e,t,n){t===void 0&&(t=[]),n===void 0&&(n=!0);let r=Pa(e),i=r===e.ownerDocument?.body,a=ma(r);if(i){let e=Ia(a);return t.concat(a,a.visualViewport||[],ba(r)?r:[],e&&n?Fa(e):[])}else return t.concat(r,Fa(r,[],n))}function Ia(e){return e.parent&&Object.getPrototypeOf(e.parent)?e.frameElement:null}function La(e){let t=ja(e),n=parseFloat(t.width)||0,r=parseFloat(t.height)||0,i=va(e),a=i?e.offsetWidth:n,o=i?e.offsetHeight:r,s=Di(n)!==a||Di(r)!==o;return s&&(n=a,r=o),{width:n,height:r,$:s}}function Ra(e){return _a(e)?e:e.contextElement}function za(e){let t=Ra(e);if(!va(t))return ki(1);let n=t.getBoundingClientRect(),{width:r,height:i,$:a}=La(t),o=(a?Di(n.width):n.width)/r,s=(a?Di(n.height):n.height)/i;return(!o||!Number.isFinite(o))&&(o=1),(!s||!Number.isFinite(s))&&(s=1),{x:o,y:s}}var Ba=ki(0);function Va(e){let t=ma(e);return!ka()||!t.visualViewport?Ba:{x:t.visualViewport.offsetLeft,y:t.visualViewport.offsetTop}}function Ha(e,t,n){return t===void 0&&(t=!1),!!n&&t&&n===ma(e)}function Ua(e,t,n,r){t===void 0&&(t=!1),n===void 0&&(n=!1);let i=e.getBoundingClientRect(),a=Ra(e),o=ki(1);t&&(r?_a(r)&&(o=za(r)):o=za(e));let s=Ha(a,n,r)?Va(a):ki(0),c=(i.left+s.x)/o.x,l=(i.top+s.y)/o.y,u=i.width/o.x,d=i.height/o.y;if(a&&r){let e=ma(a),t=_a(r)?ma(r):r,n=e,i=Ia(n);for(;i&&t!==n;){let e=za(i),t=i.getBoundingClientRect(),r=ja(i),a=t.left+(i.clientLeft+parseFloat(r.paddingLeft))*e.x,o=t.top+(i.clientTop+parseFloat(r.paddingTop))*e.y;c*=e.x,l*=e.y,u*=e.x,d*=e.y,c+=a,l+=o,n=ma(i),i=Ia(n)}}return Zi({width:u,height:d,x:c,y:l})}function Wa(e,t){let n=Ma(e).scrollLeft;return t?t.left+n:Ua(ha(e)).left+n}function Ga(e,t){let n=e.getBoundingClientRect();return{x:n.left+t.scrollLeft-Wa(e,n),y:n.top+t.scrollTop}}function Ka(e){let{elements:t,rect:n,offsetParent:r,strategy:i}=e,a=i===`fixed`,o=ha(r),s=t?Sa(t.floating):!1;if(r===o||s&&a)return n;let c={scrollLeft:0,scrollTop:0},l=ki(1),u=ki(0),d=va(r);if((d||!a)&&((pa(r)!==`body`||ba(o))&&(c=Ma(r)),d)){let e=Ua(r);l=za(r),u.x=e.x+r.clientLeft,u.y=e.y+r.clientTop}let f=o&&!d&&!a?Ga(o,c):ki(0);return{width:n.width*l.x,height:n.height*l.y,x:n.x*l.x-c.scrollLeft*l.x+u.x+f.x,y:n.y*l.y-c.scrollTop*l.y+u.y+f.y}}function qa(e){return e.getClientRects?Array.from(e.getClientRects()):[]}function Ja(e){let t=Ma(e),n=e.ownerDocument.body,r=Ei(e.scrollWidth,e.clientWidth,n.scrollWidth,n.clientWidth),i=Ei(e.scrollHeight,e.clientHeight,n.scrollHeight,n.clientHeight),a=-t.scrollLeft+Wa(e),o=-t.scrollTop;return ja(n).direction===`rtl`&&(a+=Ei(e.clientWidth,n.clientWidth)-r),{width:r,height:i,x:a,y:o}}var Ya=25;function Xa(e,t,n){n===void 0&&(n=`viewport`);let r=n===`layoutViewport`,i=ma(e),a=ha(e),o=i.visualViewport,s=a.clientWidth,c=a.clientHeight,l=0,u=0;if(o){let e=!ka()||t===`fixed`;r?e||(l=-o.offsetLeft,u=-o.offsetTop):(s=o.width,c=o.height,e&&(l=o.offsetLeft,u=o.offsetTop))}if(Wa(a)<=0){let e=a.ownerDocument,t=e.body,n=getComputedStyle(t),r=e.compatMode===`CSS1Compat`&&parseFloat(n.marginLeft)+parseFloat(n.marginRight)||0,i=Math.abs(a.clientWidth-t.clientWidth-r),o=getComputedStyle(a).scrollbarGutter===`stable both-edges`?i/2:i;o<=Ya&&(s-=o)}return{width:s,height:c,x:l,y:u}}function Za(e,t){let n=Ua(e,!0,t===`fixed`),r=n.top+e.clientTop,i=n.left+e.clientLeft,a=za(e);return{width:e.clientWidth*a.x,height:e.clientHeight*a.y,x:i*a.x,y:r*a.y}}function Qa(e,t,n){let r;if(t===`viewport`||t===`layoutViewport`)r=Xa(e,n,t);else if(t===`document`)r=Ja(ha(e));else if(_a(t))r=Za(t,n);else{let n=Va(e);r={x:t.x-n.x,y:t.y-n.y,width:t.width,height:t.height}}return Zi(r)}function $a(e,t){let n=t.get(e);if(n)return n;let r=Fa(e,[],!1).filter(e=>_a(e)&&pa(e)!==`body`),i=null,a=ja(e).position===`fixed`,o=a?Na(e):e;for(;_a(o)&&!Aa(o);){let e=ja(o),t=Da(o),n=i?i.position:a?`fixed`:``;!t&&(n===`fixed`||n===`absolute`&&e.position===`static`)?r=r.filter(e=>e!==o):i=e,o=Na(o)}return t.set(e,r),r}function eo(e){let{element:t,boundary:n,rootBoundary:r,strategy:i}=e,a=[...n===`clippingAncestors`?Sa(t)?[]:$a(t,this._c):[].concat(n),r],o=Qa(t,a[0],i),s=o.top,c=o.right,l=o.bottom,u=o.left;for(let e=1;e<a.length;e++){let n=Qa(t,a[e],i);s=Ei(n.top,s),c=Ti(n.right,c),l=Ti(n.bottom,l),u=Ei(n.left,u)}return{width:c-u,height:l-s,x:u,y:s}}function to(e){let{width:t,height:n}=La(e);return{width:t,height:n}}function no(e,t,n){let r=va(t),i=ha(t),a=n===`fixed`,o=Ua(e,!0,a,t),s={scrollLeft:0,scrollTop:0},c=ki(0);if((r||!a)&&((pa(t)!==`body`||ba(i))&&(s=Ma(t)),r)){let e=Ua(t,!0,a,t);c.x=e.x+t.clientLeft,c.y=e.y+t.clientTop}!r&&i&&(c.x=Wa(i));let l=i&&!r&&!a?Ga(i,s):ki(0);return{x:o.left+s.scrollLeft-c.x-l.x,y:o.top+s.scrollTop-c.y-l.y,width:o.width,height:o.height}}function ro(e){return ja(e).position===`static`}function io(e,t){if(!va(e)||ja(e).position===`fixed`)return null;if(t)return t(e);let n=e.offsetParent;return ha(e)===n&&(n=n.ownerDocument.body),n}function ao(e,t){let n=ma(e);if(Sa(e))return n;if(!va(e)){let t=Na(e);for(;t&&!Aa(t);){if(_a(t)&&!ro(t))return t;t=Na(t)}return n}let r=io(e,t);for(;r&&xa(r)&&ro(r);)r=io(r,t);return r&&Aa(r)&&ro(r)&&!Da(r)?n:r||Oa(e)||n}var oo=async function(e){let t=this.getOffsetParent||ao,n=this.getDimensions,r=await n(e.floating);return{reference:no(e.reference,await t(e.floating),e.strategy),floating:{x:0,y:0,width:r.width,height:r.height}}};function so(e){return ja(e).direction===`rtl`}var co={convertOffsetParentRelativeRectToViewportRelativeRect:Ka,getDocumentElement:ha,getClippingRect:eo,getOffsetParent:ao,getElementRects:oo,getClientRects:qa,getDimensions:to,getScale:za,isElement:_a,isRTL:so};function lo(e,t){return e.x===t.x&&e.y===t.y&&e.width===t.width&&e.height===t.height}function uo(e,t,n){let r=null,i,a=ha(e);function o(){var e;clearTimeout(i),(e=r)==null||e.disconnect(),r=null}function s(n,c){n===void 0&&(n=!1),c===void 0&&(c=1),o();let l=e.getBoundingClientRect(),{left:u,top:d,width:f,height:p}=l;if(n||t(),!f||!p)return;let m=Oi(d),h=Oi(a.clientWidth-(u+f)),g=Oi(a.clientHeight-(d+p)),_=Oi(u),v={rootMargin:-m+`px `+-h+`px `+-g+`px `+-_+`px`,threshold:Ei(0,Ti(1,c))||1},y=!0;function b(t){let n=t[0].intersectionRatio;if(!lo(l,e.getBoundingClientRect()))return s();if(n!==c){if(!y)return s();n?s(!1,n):i=setTimeout(()=>{s(!1,1e-7)},1e3)}y=!1}try{r=new IntersectionObserver(b,{...v,root:a.ownerDocument})}catch{r=new IntersectionObserver(b,v)}r.observe(e)}let c=ma(e),l=()=>s(n);return c.addEventListener(`resize`,l),s(!0),()=>{c.removeEventListener(`resize`,l),o()}}function fo(e,t,n,r){r===void 0&&(r={});let{ancestorScroll:i=!0,ancestorResize:a=!0,elementResize:o=typeof ResizeObserver==`function`,layoutShift:s=typeof IntersectionObserver==`function`,animationFrame:c=!1}=r,l=Ra(e),u=i||a?[...l?Fa(l):[],...t?Fa(t):[]]:[];u.forEach(e=>{i&&e.addEventListener(`scroll`,n),a&&e.addEventListener(`resize`,n)});let d=l&&s?uo(l,n,a):null,f=-1,p=null;o&&(p=new ResizeObserver(e=>{let[r]=e;r&&r.target===l&&p&&t&&(p.unobserve(t),cancelAnimationFrame(f),f=requestAnimationFrame(()=>{var e;(e=p)==null||e.observe(t)})),n()}),l&&!c&&p.observe(l),t&&p.observe(t));let m,h=c?Ua(e):null;c&&g();function g(){let t=Ua(e);h&&!lo(h,t)&&n(),h=t,m=requestAnimationFrame(g)}return n(),()=>{var e;u.forEach(e=>{i&&e.removeEventListener(`scroll`,n),a&&e.removeEventListener(`resize`,n)}),d?.(),(e=p)==null||e.disconnect(),p=null,c&&cancelAnimationFrame(m)}}var po=la,mo=ua,ho=ra,go=da,_o=oa,vo=na,yo=(e,t,n)=>{let r=new Map,i=n??{},a={...co,...i.platform,_c:r};return ta(e,t,{...i,platform:a})},bo=U(`<svg display=block viewBox="0 0 30 30"style=transform:scale(1.02)><g><path fill=none d=M23,27.8c1.1,1.2,3.4,2.2,5,2.2h2H0h2c1.7,0,3.9-1,5-2.2l6.6-7.2c0.7-0.8,2-0.8,2.7,0L23,27.8L23,27.8z></path><path stroke=none d=M23,27.8c1.1,1.2,3.4,2.2,5,2.2h2H0h2c1.7,0,3.9-1,5-2.2l6.6-7.2c0.7-0.8,2-0.8,2.7,0L23,27.8L23,27.8z>`),xo=ae();function So(){let e=F(xo);if(e===void 0)throw Error("[kobalte]: `usePopperContext` must be used within a `Popper` component");return e}var Co=30,wo=Co/2,To={top:180,right:-90,bottom:0,left:90};function Eo(e){let t=So(),[n,r]=H(q({size:Co},e),[`ref`,`style`,`size`]),i=()=>t.currentPlacement().split(`-`)[0],a=Do(t.contentRef),o=()=>a()?.getPropertyValue(`background-color`)||`none`,s=()=>a()?.getPropertyValue(`border-${i()}-color`)||`none`,c=()=>a()?.getPropertyValue(`border-${i()}-width`)||`0px`,l=()=>Number.parseInt(c())*2*(Co/n.size),u=()=>`rotate(${To[i()]} ${wo} ${wo}) translate(0 2)`;return B(Wn,V({as:`div`,ref(e){var r=Ht(t.setArrowRef,n.ref);typeof r==`function`&&r(e)},"aria-hidden":`true`,get style(){return Vt({position:`absolute`,"font-size":`${n.size}px`,width:`1em`,height:`1em`,"pointer-events":`none`,fill:o(),stroke:s(),"stroke-width":l()},n.style)}},r,{get children(){var e=bo(),t=e.firstChild;return t.firstChild.nextSibling,E(()=>Qe(t,`transform`,u())),e}}))}function Do(e){let[t,n]=w();return D(()=>{let t=e();t&&n(Zt(t).getComputedStyle(t))}),t}function Oo(e){let t=So(),[n,r]=H(e,[`ref`,`style`]);return B(Wn,V({as:`div`,ref(e){var r=Ht(t.setPositionerRef,n.ref);typeof r==`function`&&r(e)},"data-popper-positioner":``,get style(){return Vt({position:`absolute`,top:0,left:0,"min-width":`max-content`},n.style)}},r))}function ko(e){let{x:t=0,y:n=0,width:r=0,height:i=0}=e??{};if(typeof DOMRect==`function`)return new DOMRect(t,n,r,i);let a={x:t,y:n,width:r,height:i,top:n,right:t+r,bottom:n+i,left:t};return{...a,toJSON:()=>a}}function Ao(e,t){return{contextElement:e,getBoundingClientRect:()=>{let n=t(e);return n?ko(n):e?e.getBoundingClientRect():ko()}}}function jo(e){return/^(?:top|bottom|left|right)(?:-(?:start|end))?$/.test(e)}var Mo={top:`bottom`,right:`left`,bottom:`top`,left:`right`};function No(e,t){let[n,r]=e.split(`-`),i=Mo[n];return r?n===`left`||n===`right`?`${i} ${r===`start`?`top`:`bottom`}`:r===`start`?`${i} ${t===`rtl`?`right`:`left`}`:`${i} ${t===`rtl`?`left`:`right`}`:`${i} center`}function Po(e){let t=q({getAnchorRect:e=>e?.getBoundingClientRect(),placement:`bottom`,gutter:0,shift:0,flip:!0,slide:!0,overlap:!1,sameWidth:!1,fitViewport:!1,hideWhenDetached:!1,detachedPadding:0,arrowPadding:4,overflowPadding:8},e),[n,r]=w(),[i,a]=w(),[o,s]=w(t.placement),c=()=>Ao(t.anchorRef?.(),t.getAnchorRect),{direction:l}=Pr();async function u(){let e=c(),r=n(),a=i();if(!e||!r)return;let o=(a?.clientHeight||0)/2,u=typeof t.gutter==`number`?t.gutter+o:t.gutter??o;r.style.setProperty(`--kb-popper-content-overflow-padding`,`${t.overflowPadding}px`),e.getBoundingClientRect();let d=[po(({placement:e})=>({mainAxis:u,crossAxis:e.split(`-`)[1]?void 0:t.shift,alignmentAxis:t.shift}))];if(t.flip!==!1){let e=typeof t.flip==`string`?t.flip.split(` `):void 0;if(e!==void 0&&!e.every(jo))throw Error("`flip` expects a spaced-delimited list of placements");d.push(ho({padding:t.overflowPadding,fallbackPlacements:e}))}(t.slide||t.overlap)&&d.push(mo({mainAxis:t.slide,crossAxis:t.overlap,padding:t.overflowPadding})),d.push(go({padding:t.overflowPadding,apply({availableWidth:e,availableHeight:n,rects:i}){let a=Math.round(i.reference.width);e=Math.floor(e),n=Math.floor(n),r.style.setProperty(`--kb-popper-anchor-width`,`${a}px`),r.style.setProperty(`--kb-popper-content-available-width`,`${e}px`),r.style.setProperty(`--kb-popper-content-available-height`,`${n}px`),t.sameWidth&&(r.style.width=`${a}px`),t.fitViewport&&(r.style.maxWidth=`${e}px`,r.style.maxHeight=`${n}px`)}})),t.hideWhenDetached&&d.push(_o({padding:t.detachedPadding})),a&&d.push(vo({element:a,padding:t.arrowPadding}));let f=await yo(e,r,{placement:t.placement,strategy:`absolute`,middleware:d,platform:{...co,isRTL:()=>l()===`rtl`}});if(s(f.placement),t.onCurrentPlacementChange?.(f.placement),!r)return;r.style.setProperty(`--kb-popper-content-transform-origin`,No(f.placement,l()));let p=Math.round(f.x),m=Math.round(f.y),h;if(t.hideWhenDetached&&(h=f.middlewareData.hide?.referenceHidden?`hidden`:`visible`),Object.assign(r.style,{top:`0`,left:`0`,transform:`translate3d(${p}px, ${m}px, 0)`,visibility:h}),a&&f.middlewareData.arrow){let{x:e,y:t}=f.middlewareData.arrow,n=f.placement.split(`-`)[0];Object.assign(a.style,{left:e==null?``:`${e}px`,top:t==null?``:`${t}px`,[n]:`100%`})}}D(()=>{let e=c(),t=n();!e||!t||P(fo(e,t,u,{elementResize:typeof ResizeObserver==`function`}))}),D(()=>{let e=n(),r=t.contentRef?.();!e||!r||queueMicrotask(()=>{e.style.zIndex=getComputedStyle(r).zIndex})});let d={currentPlacement:o,contentRef:()=>t.contentRef?.(),setPositionerRef:r,setArrowRef:a};return B(xo.Provider,{value:d,get children(){return t.children}})}var Fo=Object.assign(Po,{Arrow:Eo,Context:xo,usePopperContext:So,Positioner:Oo}),Io=`focusScope.autoFocusOnMount`,Lo=`focusScope.autoFocusOnUnmount`,Ro={bubbles:!1,cancelable:!0},zo={stack:[],active(){return this.stack[0]},add(e){e!==this.active()&&this.active()?.pause(),this.stack=Wt(this.stack,e),this.stack.unshift(e)},remove(e){this.stack=Wt(this.stack,e),this.active()?.resume()}};function Bo(e,t){let[n,r]=w(!1),i={pause(){r(!0)},resume(){r(!1)}},a=null,o=t=>e.onMountAutoFocus?.(t),s=t=>e.onUnmountAutoFocus?.(t),c=()=>Qt(t()),l=()=>{let e=c().createElement(`span`);return e.setAttribute(`data-focus-trap`,``),e.tabIndex=0,Object.assign(e.style,Vn),e},u=()=>{let e=t();return e?Sn(e,!0).filter(e=>!e.hasAttribute(`data-focus-trap`)):[]},d=()=>{let e=u();return e.length>0?e[0]:null},f=()=>{let e=u();return e.length>0?e[e.length-1]:null},p=()=>{let e=t();if(!e)return!1;let n=Xt(e);return!n||Yt(e,n)?!1:wn(n)};D(()=>{let e=t();if(!e)return;zo.add(i);let n=Xt(e);if(!Yt(e,n)){let t=new CustomEvent(Io,Ro);e.addEventListener(Io,o),e.dispatchEvent(t),t.defaultPrevented||setTimeout(()=>{pn(d()),Xt(e)===n&&pn(e)},0)}P(()=>{e.removeEventListener(Io,o),setTimeout(()=>{let t=new CustomEvent(Lo,Ro);p()&&t.preventDefault(),e.addEventListener(Lo,s),e.dispatchEvent(t),t.defaultPrevented||pn(n??c().body),e.removeEventListener(Lo,s),zo.remove(i)},0)})}),D(()=>{let r=t();if(!r||!G(e.trapFocus)||n())return;let i=e=>{let t=e.target;t?.closest(`[data-kb-top-layer]`)||(Yt(r,t)?a=t:pn(a))},o=e=>{let t=e.relatedTarget??Xt(r);t?.closest(`[data-kb-top-layer]`)||Yt(r,t)||pn(a)};c().addEventListener(`focusin`,i),c().addEventListener(`focusout`,o),P(()=>{c().removeEventListener(`focusin`,i),c().removeEventListener(`focusout`,o)})}),D(()=>{let r=t();if(!r||!G(e.trapFocus)||n())return;let i=l();r.insertAdjacentElement(`afterbegin`,i);let a=l();r.insertAdjacentElement(`beforeend`,a);function o(e){let t=d(),n=f();e.relatedTarget===t?pn(n):pn(t)}i.addEventListener(`focusin`,o),a.addEventListener(`focusin`,o);let s=new MutationObserver(e=>{for(let t of e)t.previousSibling===a&&(a.remove(),r.insertAdjacentElement(`beforeend`,a)),t.nextSibling===i&&(i.remove(),r.insertAdjacentElement(`afterbegin`,i))});s.observe(r,{childList:!0,subtree:!1}),P(()=>{i.removeEventListener(`focusin`,o),a.removeEventListener(`focusin`,o),i.remove(),a.remove(),s.disconnect()})})}var Vo=`data-live-announcer`;function Ho(e){D(()=>{G(e.isDisabled)||P(Go(G(e.targets),G(e.root)))})}var Uo=new WeakMap,Wo=[];function Go(e,t=document.body){let n=new Set(e),r=new Set,i=e=>{for(let t of e.querySelectorAll(`[${Vo}], [${nr}]`))n.add(t);let t=e=>{if(n.has(e)||e.parentElement&&r.has(e.parentElement)&&e.parentElement.getAttribute(`role`)!==`row`)return NodeFilter.FILTER_REJECT;for(let t of n)if(e.contains(t))return NodeFilter.FILTER_SKIP;return NodeFilter.FILTER_ACCEPT},i=document.createTreeWalker(e,NodeFilter.SHOW_ELEMENT,{acceptNode:t}),o=t(e);if(o===NodeFilter.FILTER_ACCEPT&&a(e),o!==NodeFilter.FILTER_REJECT){let e=i.nextNode();for(;e!=null;)a(e),e=i.nextNode()}},a=e=>{let t=Uo.get(e)??0;e.getAttribute(`aria-hidden`)===`true`&&t===0||(t===0&&setTimeout(()=>requestAnimationFrame(()=>e.setAttribute(`aria-hidden`,`true`))),r.add(e),Uo.set(e,t+1))};Wo.length&&Wo[Wo.length-1].disconnect(),i(t);let o=new MutationObserver(e=>{for(let t of e)if(!(t.type!==`childList`||t.addedNodes.length===0)&&![...n,...r].some(e=>e.contains(t.target))){for(let e of t.removedNodes)e instanceof Element&&(n.delete(e),r.delete(e));for(let e of t.addedNodes)(e instanceof HTMLElement||e instanceof SVGElement)&&(e.dataset.liveAnnouncer===`true`||e.dataset.reactAriaTopLayer===`true`)?n.add(e):e instanceof Element&&i(e)}});o.observe(t,{childList:!0,subtree:!0});let s={observe(){o.observe(t,{childList:!0,subtree:!0})},disconnect(){o.disconnect()}};return Wo.push(s),()=>{o.disconnect();for(let e of r){let t=Uo.get(e);if(t==null)return;t===1?setTimeout(()=>requestAnimationFrame(()=>{let t=Uo.get(e);t===1?(e.removeAttribute(`aria-hidden`),Uo.delete(e)):t!=null&&t>1&&Uo.set(e,t-1)})):Uo.set(e,t-1)}s===Wo[Wo.length-1]?(Wo.pop(),Wo.length&&Wo[Wo.length-1].observe()):Wo.splice(Wo.indexOf(s),1)}}function Ko(e){let t=t=>{t.key===en.Escape&&e.onEscapeKeyDown?.(t)};D(()=>{if(G(e.isDisabled))return;let n=e.ownerDocument?.()??Qt();n.addEventListener(`keydown`,t),P(()=>{n.removeEventListener(`keydown`,t)})})}function qo(e){let t=(typeof e.composedPath==`function`?e.composedPath():void 0)?.[0]??e.target;return t instanceof Element?t:null}function Jo(e,t){if(!e)return!1;let n=t;for(;n;){if(Yt(e,n))return!0;let t=n.getRootNode();n=t instanceof ShadowRoot?t.host:null}return!1}function Yo(e,t){let n=e;for(;n;){let e=n.closest(t);if(e)return e;let r=n.getRootNode();n=r instanceof ShadowRoot?r.host:null}return null}var Xo=`interactOutside.pointerDownOutside`,Zo=`interactOutside.focusOutside`;function Qo(e,t){let n,r=Nn,i=()=>Qt(t()),a=t=>e.onPointerDownOutside?.(t),o=t=>e.onFocusOutside?.(t),s=t=>e.onInteractOutside?.(t),c=n=>{let r=qo(n);return!r||Yo(r,`[data-kb-top-layer]`)||!Jo(i(),r)||Jo(t(),r)?!1:!e.shouldExcludeElement?.(r)},l=e=>{function n(){let n=t(),r=qo(e);if(!n||!r||!c(e))return;let i=K([a,s]);r.addEventListener(Xo,i,{once:!0});let o=new CustomEvent(Xo,{bubbles:!1,cancelable:!0,detail:{originalEvent:e,isContextMenu:e.button===2||fn(e)&&e.button===0}});r.dispatchEvent(o)}e.pointerType===`touch`?(i().removeEventListener(`click`,n),r=n,i().addEventListener(`click`,n,{once:!0})):n()},u=e=>{let n=t(),r=qo(e);if(!n||!r||!c(e))return;let i=K([o,s]);r.addEventListener(Zo,i,{once:!0});let a=new CustomEvent(Zo,{bubbles:!1,cancelable:!0,detail:{originalEvent:e,isContextMenu:!1}});r.dispatchEvent(a)};D(()=>{G(e.isDisabled)||(n=window.setTimeout(()=>{i().addEventListener(`pointerdown`,l,!0)},0),i().addEventListener(`focusin`,u,!0),P(()=>{window.clearTimeout(n),i().removeEventListener(`click`,r),i().removeEventListener(`pointerdown`,l,!0),i().removeEventListener(`focusin`,u,!0)}))})}var $o=ae();function es(){return F($o)}function ts(e){let t,n=es(),[r,i]=H(e,[`ref`,`disableOutsidePointerEvents`,`excludedElements`,`onEscapeKeyDown`,`onPointerDownOutside`,`onFocusOutside`,`onInteractOutside`,`onDismiss`,`bypassTopMostLayerCheck`]),a=new Set([]),o=e=>{a.add(e);let t=n?.registerNestedLayer(e);return()=>{a.delete(e),t?.()}};Qo({shouldExcludeElement:e=>t?r.excludedElements?.some(t=>Yt(t(),e))||[...a].some(t=>Yt(t,e)):!1,onPointerDownOutside:e=>{!t||vr.isBelowPointerBlockingLayer(t)||!r.bypassTopMostLayerCheck&&!vr.isTopMostLayer(t)||(r.onPointerDownOutside?.(e),r.onInteractOutside?.(e),e.defaultPrevented||r.onDismiss?.())},onFocusOutside:e=>{r.onFocusOutside?.(e),r.onInteractOutside?.(e),e.defaultPrevented||r.onDismiss?.()}},()=>t),Ko({ownerDocument:()=>Qt(t),onEscapeKeyDown:e=>{!t||!vr.isTopMostLayer(t)||(r.onEscapeKeyDown?.(e),!e.defaultPrevented&&r.onDismiss&&(e.preventDefault(),r.onDismiss()))}}),N(()=>{if(!t)return;vr.addLayer({node:t,isPointerBlocking:r.disableOutsidePointerEvents,dismiss:r.onDismiss});let e=n?.registerNestedLayer(t);vr.assignPointerEventToLayers(),vr.disableBodyPointerEvents(t),P(()=>{t&&(vr.removeLayer(t),e?.(),vr.assignPointerEventToLayers(),vr.restoreBodyPointerEvents(t))})}),D(M([()=>t,()=>r.disableOutsidePointerEvents],([e,t])=>{if(!e)return;let n=vr.find(e);n&&n.isPointerBlocking!==t&&(n.isPointerBlocking=t,vr.assignPointerEventToLayers()),t&&vr.disableBodyPointerEvents(e),P(()=>{vr.restoreBodyPointerEvents(e)})},{defer:!0}));let s={registerNestedLayer:o};return B($o.Provider,{value:s,get children(){return B(Wn,V({as:`div`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)}},i))}})}function ns(e={}){let[t,n]=Rr({value:()=>G(e.open),defaultValue:()=>!!G(e.defaultOpen),onChange:t=>e.onOpenChange?.(t)}),r=()=>{n(!0)},i=()=>{n(!1)};return{isOpen:t,setIsOpen:n,open:r,close:i,toggle:()=>{t()?i():r()}}}var rs=[`id`,`aria-label`,`aria-labelledby`,`aria-describedby`];function is(e){let t=ii(),n=q({id:t.generateId(`field`)},e);return E(()=>P(t.registerField(G(n.id)))),{fieldProps:{id:()=>G(n.id),ariaLabel:()=>G(n[`aria-label`]),ariaLabelledBy:()=>t.getAriaLabelledBy(G(n.id),G(n[`aria-label`]),G(n[`aria-labelledby`])),ariaDescribedBy:()=>t.getAriaDescribedBy(G(n[`aria-describedby`]))}}}function as(e,t){D(M(e,e=>{if(e==null)return;let n=os(e);n!=null&&(n.addEventListener(`reset`,t,{passive:!0}),P(()=>{n.removeEventListener(`reset`,t)}))}))}function os(e){return ss(e)?e.form:e.closest(`form`)}function ss(e){return e.matches(`textarea, input, select, button`)}var cs=(e,t)=>{if(e.contains(t))return!0;let n=t;for(;n;){if(n===e)return!0;n=n._$host??n.parentElement}return!1},ls=new Map,us=e=>{D(()=>{let t=br(e.style)??{},n=br(e.properties)??[],r={};for(let n in t)r[n]=e.element.style[n];let i=ls.get(e.key);i?i.activeCount++:ls.set(e.key,{activeCount:1,originalStyles:r,properties:n.map(e=>e.key)}),Object.assign(e.element.style,e.style);for(let t of n)e.element.style.setProperty(t.key,t.value);P(()=>{let t=ls.get(e.key);if(t){if(t.activeCount!==1){t.activeCount--;return}ls.delete(e.key);for(let[n,r]of Object.entries(t.originalStyles))e.element.style[n]=r;for(let n of t.properties)e.element.style.removeProperty(n);e.element.style.length===0&&e.element.removeAttribute(`style`),e.cleanup?.()}})})},ds=(e,t)=>{switch(t){case`x`:return[e.clientWidth,e.scrollLeft,e.scrollWidth];case`y`:return[e.clientHeight,e.scrollTop,e.scrollHeight]}},fs=(e,t)=>{let n=getComputedStyle(e),r=t===`x`?n.overflowX:n.overflowY;return r===`auto`||r===`scroll`||e.tagName===`HTML`&&r===`visible`},ps=(e,t,n)=>{let r=t===`x`&&window.getComputedStyle(e).direction===`rtl`?-1:1,i=e,a=0,o=0,s=!1;do{let[e,c,l]=ds(i,t),u=l-e-r*c;(c!==0||u!==0)&&fs(i,t)&&(a+=u,o+=c),i===(n??document.documentElement)?s=!0:i=i._$host??i.parentElement}while(i&&!s);return[a,o]},[ms,hs]=w([]),gs=e=>ms().indexOf(e)===ms().length-1,_s=e=>{let t=V({element:null,enabled:!0,hideScrollbar:!0,preventScrollbarShift:!0,preventScrollbarShiftMode:`padding`,restoreScrollPosition:!0,allowPinchZoom:!1},e),n=Ne(),r=[0,0],i=null,a=null;D(()=>{br(t.enabled)&&(hs(e=>[...e,n]),P(()=>{hs(e=>e.filter(e=>e!==n))}))}),D(()=>{if(!br(t.enabled)||!br(t.hideScrollbar))return;let{documentElement:e}=document,n=window.innerWidth-e.clientWidth;if(br(t.preventScrollbarShift)){let r={overflow:`hidden`},i=[];n>0&&(br(t.preventScrollbarShiftMode)===`padding`?r.paddingRight=`calc(${window.getComputedStyle(e).paddingRight} + ${n}px)`:r.marginRight=`calc(${window.getComputedStyle(e).marginRight} + ${n}px)`,i.push({key:`--scrollbar-width`,value:`${n}px`}));let a=window.scrollY,o=window.scrollX;us({key:`prevent-scroll`,element:e,style:r,properties:i,cleanup:()=>{br(t.restoreScrollPosition)&&n>0&&window.scrollTo(o,a)}})}else us({key:`prevent-scroll`,element:e,style:{overflow:`hidden`}})}),D(()=>{!gs(n)||!br(t.enabled)||(document.addEventListener(`wheel`,s,{passive:!1}),document.addEventListener(`touchstart`,o,{passive:!1}),document.addEventListener(`touchmove`,c,{passive:!1}),P(()=>{document.removeEventListener(`wheel`,s),document.removeEventListener(`touchstart`,o),document.removeEventListener(`touchmove`,c)}))});let o=e=>{r=ys(e),i=null,a=null},s=e=>{let n=e.target,r=br(t.element),i=vs(e),a=Math.abs(i[0])>Math.abs(i[1])?`x`:`y`,o=bs(n,a,a===`x`?i[0]:i[1],r),s;s=r&&cs(r,n)?!o:!0,s&&e.cancelable&&e.preventDefault()},c=e=>{let n=br(t.element),o=e.target,s;if(e.touches.length===2)s=!br(t.allowPinchZoom);else{if(i==null||a===null){let t=ys(e).map((e,t)=>r[t]-e),n=Math.abs(t[0])>Math.abs(t[1])?`x`:`y`;i=n,a=n===`x`?t[0]:t[1]}if(o.type===`range`)s=!1;else{let e=bs(o,i,a,n);s=n&&cs(n,o)?!e:!0}}s&&e.cancelable&&e.preventDefault()}},vs=e=>[e.deltaX,e.deltaY],ys=e=>e.changedTouches[0]?[e.changedTouches[0].clientX,e.changedTouches[0].clientY]:[0,0],bs=(e,t,n,r)=>{let[i,a]=ps(e,t,r!==null&&cs(r,e)?r:void 0);return!(n>0&&Math.abs(i)<=1||n<0&&Math.abs(a)<1)},xs=_s;function Ss(e){let t,n=ii(),[r,i]=H(q({id:n.generateId(`label`)},e),[`ref`]),a=Hn(()=>t,()=>`label`);return D(()=>P(n.registerLabel(i.id))),B(Wn,V({as:`label`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)},get for(){return qe(()=>a()===`label`)()?n.fieldId():void 0}},()=>n.dataset(),i))}function Cs(e){let t=ii(),[n,r]=H(q({id:t.generateId(`error-message`)},e),[`forceMount`]),i=()=>t.validationState()===`invalid`;return D(()=>{i()&&P(t.registerErrorMessage(r.id))}),B(Ie,{get when(){return n.forceMount||i()},get children(){return B(Wn,V({as:`div`},()=>t.dataset(),r))}})}Ze([`pointerdown`,`click`]),Math.PI*2,Ze([`click`]),Kn({},{Description:()=>ai,ErrorMessage:()=>Cs,Input:()=>Es,Label:()=>Ss,Root:()=>Os,TextArea:()=>ks,TextField:()=>js,useTextFieldContext:()=>Ts});var ws=ae();function Ts(){let e=F(ws);if(e===void 0)throw Error("[kobalte]: `useTextFieldContext` must be used within a `TextField` component");return e}function Es(e){return B(Ds,V({type:`text`},e))}function Ds(e){let t=ii(),n=Ts(),[r,i,a]=H(q({id:n.generateId(`input`)},e),[`onInput`],rs),{fieldProps:o}=is(i);return B(Wn,V({as:`input`,get id(){return o.id()},get name(){return t.name()},get value(){return n.value()},get required(){return t.isRequired()},get disabled(){return t.isDisabled()},get readonly(){return t.isReadOnly()},get"aria-label"(){return o.ariaLabel()},get"aria-labelledby"(){return o.ariaLabelledBy()},get"aria-describedby"(){return o.ariaDescribedBy()},get"aria-invalid"(){return t.validationState()===`invalid`||void 0},get"aria-required"(){return t.isRequired()||void 0},get"aria-disabled"(){return t.isDisabled()||void 0},get"aria-readonly"(){return t.isReadOnly()||void 0},get onInput(){return K([r.onInput,n.onInput])}},()=>t.dataset(),a))}function Os(e){let t,[n,r,i]=H(q({id:`textfield-${Ne()}`},e),[`ref`,`value`,`defaultValue`,`onChange`],ti),a=n.value,[o,s]=Lr({value:()=>a===void 0?void 0:n.value??``,defaultValue:()=>n.defaultValue,onChange:e=>n.onChange?.(e)}),{formControlContext:c}=ni(r);as(()=>t,()=>s(n.defaultValue??``));let l={value:o,generateId:Jt(()=>G(r.id)),onInput:e=>{if(c.isReadOnly()||c.isDisabled())return;let t=e.target;s(t.value),t.value=o()??``}};return B(ri.Provider,{value:c,get children(){return B(ws.Provider,{value:l,get children(){return B(Wn,V({as:`div`,ref(e){var r=Ht(e=>t=e,n.ref);typeof r==`function`&&r(e)},role:`group`,get id(){return G(r.id)}},()=>c.dataset(),i))}})}})}function ks(e){let t,n=Ts(),[r,i]=H(q({id:n.generateId(`textarea`)},e),[`ref`,`autoResize`,`submitOnEnter`,`onKeyPress`]);D(M([()=>t,()=>r.autoResize,()=>n.value()],([e,t])=>{!e||!t||As(e)}));let a=e=>{t&&r.submitOnEnter&&e.key===`Enter`&&!e.shiftKey&&t.form&&(t.form.requestSubmit(),e.preventDefault())};return B(Ds,V({as:`textarea`,get"aria-multiline"(){return r.submitOnEnter?`false`:void 0},get onKeyPress(){return K([r.onKeyPress,a])},ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)}},i))}function As(e){let t=e.style.alignSelf,n=e.style.overflow;`MozAppearance`in e.style||(e.style.overflow=`hidden`),e.style.alignSelf=`start`,e.style.height=`auto`,e.style.height=`${e.scrollHeight+(e.offsetHeight-e.clientHeight)}px`,e.style.overflow=n,e.style.alignSelf=t}var js=Object.assign(Os,{Description:ai,ErrorMessage:Cs,Input:Es,Label:Ss,TextArea:ks});Ze([`click`]),Ze([`click`]);var Ms=Object.freeze({skin:`lunar`,density:`compact`,motion:`system`,glass:!0,roundness:100});function Ns(e,t){e.classList.add(`br-uikit`),e.dataset.skin=t.skin,e.dataset.density=t.density,e.dataset.motion=t.motion,e.dataset.glass=String(t.glass);let n=Number.isFinite(t.roundness)?Math.min(140,Math.max(20,t.roundness)):Ms.roundness;e.style.setProperty(`--br-roundness`,String(n/100))}Kn({},{Arrow:()=>Eo,Content:()=>Is,Description:()=>ai,ErrorMessage:()=>Cs,HiddenSelect:()=>Ls,Icon:()=>Rs,Item:()=>_i,ItemDescription:()=>vi,ItemIndicator:()=>yi,ItemLabel:()=>bi,Label:()=>zs,Listbox:()=>Bs,Portal:()=>Vs,Root:()=>Us,Section:()=>Si,Select:()=>qs,Trigger:()=>Ws,Value:()=>Gs,useSelectContext:()=>Fs});var Ps=ae();function Fs(){let e=F(Ps);if(e===void 0)throw Error("[kobalte]: `useSelectContext` must be used within a `Select` component");return e}function Is(e){let t,n=Fs(),[r,i]=H(e,[`ref`,`style`,`onCloseAutoFocus`,`onFocusOutside`]),a=e=>{n.close()},o=e=>{r.onFocusOutside?.(e),n.isOpen()&&n.isModal()&&e.preventDefault()};return Ho({isDisabled:()=>!(n.isOpen()&&n.isModal()),targets:()=>t?[t]:[]}),xs({element:()=>t??null,enabled:()=>n.contentPresent()&&n.preventScroll()}),Bo({trapFocus:()=>n.isOpen()&&n.isModal(),onMountAutoFocus:e=>{e.preventDefault()},onUnmountAutoFocus:e=>{r.onCloseAutoFocus?.(e),e.defaultPrevented||(pn(n.triggerRef()),e.preventDefault())}},()=>t),B(Ie,{get when(){return n.contentPresent()},get children(){return B(Fo.Positioner,{get children(){return B(ts,V({ref(e){var i=Ht(e=>{n.setContentRef(e),t=e},r.ref);typeof i==`function`&&i(e)},get disableOutsidePointerEvents(){return qe(()=>!!n.isModal())()&&n.isOpen()},get excludedElements(){return[n.triggerRef]},get style(){return Vt({"--kb-select-content-transform-origin":`var(--kb-popper-content-transform-origin)`,position:`relative`},r.style)},onEscapeKeyDown:a,onFocusOutside:o,get onDismiss(){return n.close}},()=>n.dataset(),i))}})}})}function Ls(e){let t=Fs();return B(ci,V({get collection(){return t.listState().collection()},get selectionManager(){return t.listState().selectionManager()},get isOpen(){return t.isOpen()},get isMultiple(){return t.isMultiple()},get isVirtualized(){return t.isVirtualized()},focusTrigger:()=>t.triggerRef()?.focus()},e))}function Rs(e){let t=Fs();return B(Wn,V({as:`span`,"aria-hidden":`true`},()=>t.dataset(),q({children:`▼`},e)))}function zs(e){let t=Fs(),[n,r]=H(e,[`onClick`]);return B(Ss,V({as:`span`,onClick:e=>{dn(e,n.onClick),t.isDisabled()||t.triggerRef()?.focus()}},r))}function Bs(e){let t=Fs(),[n,r]=H(q({id:t.generateId(`listbox`)},e),[`ref`,`id`,`onKeyDown`]);return D(()=>P(t.registerListboxId(n.id))),B(xi,V({ref(e){var r=Ht(t.setListboxRef,n.ref);typeof r==`function`&&r(e)},get id(){return n.id},get state(){return t.listState()},get virtualized(){return t.isVirtualized()},get autoFocus(){return t.autoFocus()},shouldSelectOnPressUp:!0,shouldFocusOnHover:!0,get shouldFocusWrap(){return t.shouldFocusWrap()},get disallowTypeAhead(){return t.disallowTypeAhead()},get"aria-labelledby"(){return t.listboxAriaLabelledBy()},get renderItem(){return t.renderItem},get renderSection(){return t.renderSection},onKeyDown:e=>{dn(e,n.onKeyDown),e.key===`Escape`&&e.preventDefault()}},r))}function Vs(e){let t=Fs();return B(Ie,{get when(){return t.contentPresent()},get children(){return B(St,e)}})}function Hs(e){let[t,n,r,i]=H(q({id:`select-${Ne()}`,selectionMode:`single`,disallowEmptySelection:!1,closeOnSelection:e.selectionMode===`single`,allowDuplicateSelectionEvents:!0,gutter:8,sameWidth:!0,modal:!1},e),`itemComponent.sectionComponent.open.defaultOpen.onOpenChange.value.defaultValue.onChange.placeholder.options.optionValue.optionTextValue.optionDisabled.optionGroupChildren.keyboardDelegate.allowDuplicateSelectionEvents.disallowEmptySelection.closeOnSelection.disallowTypeAhead.shouldFocusWrap.selectionBehavior.selectionMode.virtualized.modal.preventScroll.forceMount`.split(`.`),[`getAnchorRect`,`placement`,`gutter`,`shift`,`flip`,`slide`,`overlap`,`sameWidth`,`fitViewport`,`hideWhenDetached`,`detachedPadding`,`arrowPadding`,`overflowPadding`],ti),[a,o]=w(),[s,c]=w(),[l,u]=w(),[d,f]=w(),[p,m]=w(),[h,g]=w(),[_,v]=w(),[y,b]=w(!0),x=e=>{let n=t.optionValue;return String(n==null?e:qt(n)?n(e):e[n])},S=O(()=>{let e=t.optionGroupChildren;return e==null?t.options:t.options.flatMap(t=>t[e]??t)}),C=O(()=>S().map(e=>x(e))),T=e=>[...e].map(e=>S().find(t=>x(t)===e)).filter(e=>e!=null),E=ns({open:()=>t.open,defaultOpen:()=>t.defaultOpen,onOpenChange:e=>t.onOpenChange?.(e)}),k=ei({selectedKeys:()=>t.value==null?t.value:t.value.map(x),defaultSelectedKeys:()=>t.defaultValue==null?t.defaultValue:t.defaultValue.map(x),onSelectionChange:e=>{t.onChange?.(T(e)),t.closeOnSelection&&te()},allowDuplicateSelectionEvents:()=>G(t.allowDuplicateSelectionEvents),disallowEmptySelection:()=>G(t.disallowEmptySelection),selectionBehavior:()=>G(t.selectionBehavior),selectionMode:()=>t.selectionMode,dataSource:()=>t.options??[],getKey:()=>t.optionValue,getTextValue:()=>t.optionTextValue,getDisabled:()=>t.optionDisabled,getSectionChildren:()=>t.optionGroupChildren}),A=O(()=>T(k.selectionManager().selectedKeys())),j=e=>{k.selectionManager().toggleSelection(x(e))},{present:N}=xr({show:()=>t.forceMount||E.isOpen(),element:()=>p()??null}),P=()=>{let e=h();e&&pn(e)},ee=e=>{if(t.options.length<=0)return;b(e),E.open();let n=k.selectionManager().firstSelectedKey();n??(e===`first`?n=k.collection().getFirstKey():e===`last`&&(n=k.collection().getLastKey())),P(),k.selectionManager().setFocused(!0),k.selectionManager().setFocusedKey(n)},te=()=>{E.close(),k.selectionManager().setFocused(!1),k.selectionManager().setFocusedKey(void 0)},ne=e=>{E.isOpen()?te():ee(e)},{formControlContext:re}=ni(r);as(d,()=>{let e=t.defaultValue?[...t.defaultValue].map(x):new Br;k.selectionManager().setSelectedKeys(e)});let ie=Ir({usage:`search`,sensitivity:`base`}),ae=O(()=>G(t.keyboardDelegate)||new di(k.collection,void 0,ie)),F=e=>t.itemComponent?.({item:e}),oe=e=>t.sectionComponent?.({section:e});D(M([C],([e])=>{let t=[...k.selectionManager().selectedKeys()].filter(t=>e.includes(t));k.selectionManager().setSelectedKeys(t)},{defer:!0}));let se=O(()=>({"data-expanded":E.isOpen()?``:void 0,"data-closed":E.isOpen()?void 0:``})),ce={dataset:se,isOpen:E.isOpen,isDisabled:()=>re.isDisabled()??!1,isMultiple:()=>G(t.selectionMode)===`multiple`,isVirtualized:()=>t.virtualized??!1,isModal:()=>t.modal??!1,preventScroll:()=>t.preventScroll??ce.isModal(),disallowTypeAhead:()=>t.disallowTypeAhead??!1,shouldFocusWrap:()=>t.shouldFocusWrap??!1,selectedOptions:A,contentPresent:N,autoFocus:y,triggerRef:d,listState:()=>k,keyboardDelegate:ae,triggerId:a,valueId:s,listboxId:l,listboxAriaLabelledBy:_,setListboxAriaLabelledBy:v,setTriggerRef:f,setContentRef:m,setListboxRef:g,open:ee,close:te,toggle:ne,placeholder:()=>t.placeholder,renderItem:F,renderSection:oe,removeOptionFromSelection:j,generateId:Jt(()=>G(r.id)),registerTriggerId:yr(o),registerValueId:yr(c),registerListboxId:yr(u)};return B(ri.Provider,{value:re,get children(){return B(Ps.Provider,{value:ce,get children(){return B(Fo,V({anchorRef:d,contentRef:p},n,{get children(){return B(Wn,V({as:`div`,role:`group`,get id(){return G(r.id)}},()=>re.dataset(),se,i))}}))}})}})}function Us(e){let[t,n]=H(e,[`value`,`defaultValue`,`onChange`,`multiple`]),r=O(()=>t.value==null||t.multiple?t.value:[t.value]),i=O(()=>t.defaultValue==null||t.multiple?t.defaultValue:[t.defaultValue]);return B(Hs,V({get value(){return r()},get defaultValue(){return i()},onChange:e=>{e!==r()&&(t.multiple?t.onChange?.(e??[]):t.onChange?.(e[0]??null))},get selectionMode(){return t.multiple?`multiple`:`single`}},n))}function Ws(e){let t=ii(),n=Fs(),[r,i,a]=H(q({id:n.generateId(`trigger`)},e),[`ref`,`disabled`,`onPointerDown`,`onClick`,`onKeyDown`,`onFocus`,`onBlur`],rs),o=()=>n.listState().selectionManager(),s=()=>n.keyboardDelegate(),c=()=>r.disabled||n.isDisabled(),{fieldProps:l}=is(i),{typeSelectHandlers:u}=qr({keyboardDelegate:s,selectionManager:o,onTypeSelect:e=>o().select(e)}),d=()=>[n.listboxAriaLabelledBy(),n.valueId()].filter(Boolean).join(` `)||void 0;return D(()=>P(n.registerTriggerId(l.id()))),D(()=>{n.setListboxAriaLabelledBy([l.ariaLabelledBy(),l.ariaLabel()&&!l.ariaLabelledBy()?l.id():null].filter(Boolean).join(` `)||void 0)}),B(Yn,V({ref(e){var t=Ht(n.setTriggerRef,r.ref);typeof t==`function`&&t(e)},get id(){return l.id()},get disabled(){return c()},"aria-haspopup":`listbox`,get"aria-expanded"(){return n.isOpen()},get"aria-controls"(){return qe(()=>!!n.isOpen())()?n.listboxId():void 0},get"aria-label"(){return l.ariaLabel()},get"aria-labelledby"(){return d()},get"aria-describedby"(){return l.ariaDescribedBy()},onPointerDown:e=>{dn(e,r.onPointerDown),e.currentTarget.dataset.pointerType=e.pointerType,!c()&&e.pointerType!==`touch`&&e.button===0&&(e.preventDefault(),n.toggle(!0))},onClick:e=>{dn(e,r.onClick),!c()&&e.currentTarget.dataset.pointerType===`touch`&&n.toggle(!0)},onKeyDown:e=>{if(dn(e,r.onKeyDown),!c())switch(dn(e,u.onKeyDown),e.key){case`Enter`:case` `:case`ArrowDown`:e.stopPropagation(),e.preventDefault(),n.toggle(`first`);break;case`ArrowUp`:e.stopPropagation(),e.preventDefault(),n.toggle(`last`);break;case`ArrowLeft`:{if(e.preventDefault(),n.isMultiple())return;let t=o().firstSelectedKey(),r=t==null?s().getFirstKey?.():s().getKeyAbove?.(t);r!=null&&o().select(r);break}case`ArrowRight`:{if(e.preventDefault(),n.isMultiple())return;let t=o().firstSelectedKey(),r=t==null?s().getFirstKey?.():s().getKeyBelow?.(t);r!=null&&o().select(r);break}}},onFocus:e=>{dn(e,r.onFocus),!o().isFocused()&&o().setFocused(!0)},onBlur:e=>{dn(e,r.onBlur),!n.isOpen()&&o().setFocused(!1)}},()=>n.dataset(),()=>t.dataset(),a))}function Gs(e){let t=ii(),n=Fs(),[r,i]=H(q({id:n.generateId(`value`)},e),[`id`,`children`]),a=()=>n.listState().selectionManager(),o=()=>{let e=a().selectedKeys();return e.size===1&&e.has(``)?!0:a().isEmpty()};return D(()=>P(n.registerValueId(r.id))),B(Wn,V({as:`span`,get id(){return r.id},get"data-placeholder-shown"(){return o()?``:void 0}},()=>t.dataset(),i,{get children(){return B(Ie,{get when(){return!o()},get fallback(){return n.placeholder()},get children(){return B(Ks,{state:{selectedOption:()=>n.selectedOptions()[0],selectedOptions:()=>n.selectedOptions(),remove:e=>n.removeOptionFromSelection(e),clear:()=>a().clearSelection()},get children(){return r.children}})}})}}))}function Ks(e){return qe(oe(()=>{let t=e.children;return qt(t)?t(e.state):t}))}var qs=Object.assign(Us,{Arrow:Eo,Content:Is,Description:ai,ErrorMessage:Cs,HiddenSelect:Ls,Icon:Rs,Item:_i,ItemDescription:vi,ItemIndicator:yi,ItemLabel:bi,Label:zs,Listbox:Bs,Portal:Vs,Section:Si,Trigger:Ws,Value:Gs});function Js(e={}){let[t,n]=Rr({value:()=>G(e.isSelected),defaultValue:()=>!!G(e.defaultIsSelected),onChange:t=>e.onSelectedChange?.(t)});return{isSelected:t,setIsSelected:t=>{!G(e.isReadOnly)&&!G(e.isDisabled)&&n(t)},toggle:()=>{!G(e.isReadOnly)&&!G(e.isDisabled)&&n(!t())}}}function Ys(e,t){let n=new ResizeObserver(e);return P(n.disconnect.bind(n)),{observe:e=>n.observe(e,t),unobserve:n.unobserve.bind(n)}}function Xs(e,t,n){let r=new WeakMap,{observe:i,unobserve:a}=Ys(e=>{for(let n of e){let{contentRect:e,target:i}=n,a=Math.round(e.width),o=Math.round(e.height),s=r.get(i);(!s||s.width!==a||s.height!==o)&&(t(e,i,n),r.set(i,{width:a,height:o}))}},n);D(t=>{let n=Dt(kt(G(e)));return Mt(n,t,i,a),n},[])}var Zs=ae();function Qs(){return F(Zs)}function $s(){let e=Qs();if(e===void 0)throw Error("[kobalte]: `useDomCollectionContext` must be used within a `DomCollectionProvider` component");return e}function ec(e,t){return!!(t.compareDocumentPosition(e)&Node.DOCUMENT_POSITION_PRECEDING)}function tc(e,t){let n=t.ref();if(!n)return-1;let r=e.length;if(!r)return-1;for(;r--;){let t=e[r]?.ref();if(t&&ec(t,n))return r+1}return 0}function nc(e){let t=e.map((e,t)=>[t,e]),n=!1;return t.sort(([e,t],[r,i])=>{let a=t.ref(),o=i.ref();return a===o||!a||!o?0:ec(a,o)?(e>r&&(n=!0),-1):(e<r&&(n=!0),1)}),n?t.map(([e,t])=>t):e}function rc(e,t){let n=nc(e);e!==n&&t(n)}function ic(e){let t=e[0],n=e[e.length-1]?.ref(),r=t?.ref()?.parentElement;for(;r;){if(n&&r.contains(n))return r;r=r.parentElement}return Qt(r).body}function ac(e,t){D(()=>{let n=setTimeout(()=>{rc(e(),t)});P(()=>clearTimeout(n))})}function oc(e,t){if(typeof IntersectionObserver!=`function`){ac(e,t);return}let n=[];D(()=>{let r=()=>{let r=!!n.length;n=e(),r&&rc(e(),t)},i=ic(e()),a=new IntersectionObserver(r,{root:i});for(let t of e()){let e=t.ref();e&&a.observe(e)}P(()=>a.disconnect())})}function sc(e={}){let[t,n]=zr({value:()=>G(e.items),onChange:t=>e.onItemsChange?.(t)});oc(t,n);let r=e=>(n(t=>Ut(t,e,tc(t,e))),()=>{n(t=>{let n=t.filter(t=>t.ref()!==e.ref());return t.length===n.length?t:n})});return{DomCollectionProvider:e=>B(Zs.Provider,{value:{registerItem:r},get children(){return e.children}})}}function cc(e){let t=$s(),n=q({shouldRegisterItem:!0},e);D(()=>{n.shouldRegisterItem&&P(t.registerItem(n.getItem()))})}var lc=class{collection;direction;orientation;constructor(e,t,n){this.collection=e,this.direction=t,this.orientation=n}flipDirection(){return this.direction()===`rtl`&&this.orientation()===`horizontal`}getKeyLeftOf(e){if(this.flipDirection())return this.getNextKey(e);if(this.orientation()===`horizontal`)return this.getPreviousKey(e)}getKeyRightOf(e){if(this.flipDirection())return this.getPreviousKey(e);if(this.orientation()===`horizontal`)return this.getNextKey(e)}getKeyAbove(e){if(this.orientation()===`vertical`)return this.getPreviousKey(e)}getKeyBelow(e){if(this.orientation()===`vertical`)return this.getNextKey(e)}getFirstKey(){let e=this.collection().getFirstKey();if(e!=null)return this.collection().getItem(e)?.disabled&&(e=this.getNextKey(e)),e}getLastKey(){let e=this.collection().getLastKey();if(e!=null)return this.collection().getItem(e)?.disabled&&(e=this.getPreviousKey(e)),e}getNextKey(e){let t=e,n;do if(t=this.collection().getKeyAfter(t)??this.collection().getFirstKey(),t==null||(n=this.collection().getItem(t),n==null))return;while(n.disabled);return t}getPreviousKey(e){let t=e,n;do if(t=this.collection().getKeyBefore(t)??this.collection().getLastKey(),t==null||(n=this.collection().getItem(t),n==null))return;while(n.disabled);return t}};Kn({},{Content:()=>fc,Indicator:()=>pc,List:()=>mc,Root:()=>gc,Tabs:()=>vc,Trigger:()=>_c,useTabsContext:()=>dc});var uc=ae();function dc(){let e=F(uc);if(e===void 0)throw Error("[kobalte]: `useTabsContext` must be used within a `Tabs` component");return e}function fc(e){let[t,n]=w(),r=dc(),[i,a]=H(e,[`ref`,`id`,`value`,`forceMount`]),[o,s]=w(0),c=()=>i.id??r.generateContentId(i.value),l=()=>r.listState().selectedKey()===i.value,{present:u}=xr({show:()=>i.forceMount||l(),element:()=>t()??null});return D(M([()=>t(),()=>u()],([e,t])=>{if(e==null||!t)return;let n=()=>{s(An(e,{tabbable:!0}).nextNode()?void 0:0)};n();let r=new MutationObserver(n);r.observe(e,{subtree:!0,childList:!0,attributes:!0,attributeFilter:[`tabindex`,`disabled`]}),P(()=>{r.disconnect()})})),D(M([()=>i.value,c],([e,t])=>{r.contentIdsMap().set(e,t)})),B(Ie,{get when(){return u()},get children(){return B(Wn,V({as:`div`,ref(e){var t=Ht(n,i.ref);typeof t==`function`&&t(e)},get id(){return c()},role:`tabpanel`,get tabIndex(){return o()},get"aria-labelledby"(){return r.triggerIdsMap().get(i.value)},get"data-orientation"(){return r.orientation()},get"data-selected"(){return l()?``:void 0}},a))}})}function pc(e){let t=dc(),[n,r]=H(e,[`style`]),[i,a]=w(),{direction:o}=Pr(),s=()=>{let e=t.selectedTab();if(e==null||e.getClientRects().length===0)return;let n={transform:void 0,width:void 0,height:void 0,transition:i()==null?`none`:void 0},r=o()===`rtl`?-1*(e.offsetParent?.offsetWidth-e.offsetWidth-e.offsetLeft):e.offsetLeft;n.transform=t.orientation()===`vertical`?`translateY(${e.offsetTop}px)`:`translateX(${r}px)`,t.orientation()===`horizontal`?n.width=`${e.offsetWidth}px`:n.height=`${e.offsetHeight}px`,a(n)};D(M([t.selectedTab,t.orientation,o],()=>{i()!=null&&s()},{defer:!0}));let[c,l]=w(!1),u=null,d=null;return Xs(t.selectedTab,(e,t)=>{if(d!==t){d=t,s();return}l(!0),u&&clearTimeout(u),u=setTimeout(()=>{u=null,l(!1)},1),s()}),B(Wn,V({as:`div`,role:`presentation`,get style(){return Vt(i()??{visibility:`hidden`},n.style)},get"data-orientation"(){return t.orientation()},get"data-resizing"(){return c()}},r))}function mc(e){let t,n=dc(),[r,i]=H(e,[`ref`,`onKeyDown`,`onMouseDown`,`onFocusIn`,`onFocusOut`]),{direction:a}=Pr(),o=new lc(()=>n.listState().collection(),a,n.orientation),s=Xr({selectionManager:()=>n.listState().selectionManager(),keyboardDelegate:()=>o,selectOnFocus:()=>n.activationMode()===`automatic`,shouldFocusWrap:!1,disallowEmptySelection:!0},()=>t);return D(()=>{if(t==null)return;let e=t.querySelector(`[data-key="${n.listState().selectedKey()}"]`);e!=null&&n.setSelectedTab(e)}),B(Wn,V({as:`div`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)},role:`tablist`,get"aria-orientation"(){return n.orientation()},get"data-orientation"(){return n.orientation()},get onKeyDown(){return K([r.onKeyDown,s.onKeyDown])},get onMouseDown(){return K([r.onMouseDown,s.onMouseDown])},get onFocusIn(){return K([r.onFocusIn,s.onFocusIn])},get onFocusOut(){return K([r.onFocusOut,s.onFocusOut])}},i))}function hc(e){let[t,n]=Lr({value:()=>G(e.selectedKey),defaultValue:()=>G(e.defaultSelectedKey),onChange:t=>e.onSelectionChange?.(t)}),r=O(()=>{let e=t();return e==null?[]:[e]}),[,i]=H(e,[`onSelectionChange`]),{collection:a,selectionManager:o}=ei(V(i,{selectionMode:`single`,disallowEmptySelection:!0,allowDuplicateSelectionEvents:!0,selectedKeys:r,onSelectionChange:r=>{let i=r.values().next().value;i!==void 0&&(i===t()&&e.onSelectionChange?.(i),n(i))}}));return{collection:a,selectionManager:o,selectedKey:t,setSelectedKey:n,selectedItem:O(()=>{let e=t();return e==null?void 0:a().getItem(e)})}}function gc(e){let[t,n]=H(q({id:`tabs-${Ne()}`,orientation:`horizontal`,activationMode:`automatic`},e),[`value`,`defaultValue`,`onChange`,`orientation`,`activationMode`,`disabled`]),[r,i]=w([]),[a,o]=w(),{DomCollectionProvider:s}=sc({items:r,onItemsChange:i}),c=hc({selectedKey:()=>t.value,defaultSelectedKey:()=>t.defaultValue,onSelectionChange:e=>t.onChange?.(String(e)),dataSource:r}),l=c.selectedKey();D(M([()=>c.selectionManager(),()=>c.collection(),()=>c.selectedKey()],([e,t,n])=>{let r=n;if(e.isEmpty()||r==null||!t.getItem(r)){r=t.getFirstKey();let n=r==null?void 0:t.getItem(r);for(;n?.disabled&&n.key!==t.getLastKey();)r=t.getKeyAfter(n.key),n=r==null?void 0:t.getItem(r);n?.disabled&&r===t.getLastKey()&&(r=t.getFirstKey()),r!=null&&e.setSelectedKeys([r])}(e.focusedKey()==null||!e.isFocused()&&r!==l)&&e.setFocusedKey(r),l=r}));let u=new Map,d=new Map,f={isDisabled:()=>t.disabled??!1,orientation:()=>t.orientation,activationMode:()=>t.activationMode,triggerIdsMap:()=>u,contentIdsMap:()=>d,listState:()=>c,selectedTab:a,setSelectedTab:o,generateTriggerId:e=>`${n.id}-trigger-${e}`,generateContentId:e=>`${n.id}-content-${e}`};return B(s,{get children(){return B(uc.Provider,{value:f,get children(){return B(Wn,V({as:`div`,get"data-orientation"(){return f.orientation()}},n))}})}})}function _c(e){let t,n=dc(),[r,i]=H(q({type:`button`},e),[`ref`,`id`,`value`,`disabled`,`onPointerDown`,`onPointerUp`,`onClick`,`onKeyDown`,`onMouseDown`,`onFocus`]),a=()=>r.id??n.generateTriggerId(r.value),o=()=>n.listState().selectionManager().focusedKey()===r.value,s=()=>r.disabled||n.isDisabled(),c=()=>n.contentIdsMap().get(r.value);cc({getItem:()=>({ref:()=>t,type:`item`,key:r.value,textValue:``,disabled:s()})});let l=Zr({key:()=>r.value,selectionManager:()=>n.listState().selectionManager(),disabled:s},()=>t),u=e=>{ln()&&pn(e.currentTarget)};return D(M([()=>r.value,a],([e,t])=>{n.triggerIdsMap().set(e,t)})),B(Wn,V({as:`button`,ref(e){var n=Ht(e=>t=e,r.ref);typeof n==`function`&&n(e)},get id(){return a()},role:`tab`,get tabIndex(){return qe(()=>!s())()?l.tabIndex():void 0},get disabled(){return s()},get"aria-selected"(){return l.isSelected()},get"aria-disabled"(){return s()||void 0},get"aria-controls"(){return qe(()=>!!l.isSelected())()?c():void 0},get"data-key"(){return l.dataKey()},get"data-orientation"(){return n.orientation()},get"data-selected"(){return l.isSelected()?``:void 0},get"data-highlighted"(){return o()?``:void 0},get"data-disabled"(){return s()?``:void 0},get onPointerDown(){return K([r.onPointerDown,l.onPointerDown])},get onPointerUp(){return K([r.onPointerUp,l.onPointerUp])},get onClick(){return K([r.onClick,l.onClick,u])},get onKeyDown(){return K([r.onKeyDown,l.onKeyDown])},get onMouseDown(){return K([r.onMouseDown,l.onMouseDown])},get onFocus(){return K([r.onFocus,l.onFocus])}},i))}var vc=Object.assign(gc,{Content:fc,Indicator:pc,List:mc,Trigger:_c});Kn({},{Root:()=>yc,Separator:()=>bc});function yc(e){let t,[n,r]=H(q({orientation:`horizontal`},e),[`ref`,`orientation`]),i=Hn(()=>t,()=>`hr`);return B(Wn,V({as:`hr`,ref(e){var r=Ht(e=>t=e,n.ref);typeof r==`function`&&r(e)},get role(){return i()===`hr`?void 0:`separator`},get"aria-orientation"(){return n.orientation===`vertical`?`vertical`:void 0},get"data-orientation"(){return n.orientation}},r))}var bc=yc,xc=ae();function Sc(){return F(xc)}var Cc=ae();function wc(){return F(Cc)}var Tc=ae();function Ec(){return F(Tc)}function Dc(){let e=Ec();if(e===void 0)throw Error("[kobalte]: `useMenuContext` must be used within a `Menu` component");return e}var Oc=ae();function kc(){let e=F(Oc);if(e===void 0)throw Error("[kobalte]: `useMenuRootContext` must be used within a `MenuRoot` component");return e}function Ac(e,t,n){let r=e.split(`-`)[0],i=n.getBoundingClientRect(),a=[],o=t.clientX,s=t.clientY;switch(r){case`top`:a.push([o,s+5]),a.push([i.left,i.bottom]),a.push([i.left,i.top]),a.push([i.right,i.top]),a.push([i.right,i.bottom]);break;case`right`:a.push([o-5,s]),a.push([i.left,i.top]),a.push([i.right,i.top]),a.push([i.right,i.bottom]),a.push([i.left,i.bottom]);break;case`bottom`:a.push([o,s-5]),a.push([i.right,i.top]),a.push([i.right,i.bottom]),a.push([i.left,i.bottom]),a.push([i.left,i.top]);break;case`left`:a.push([o+5,s]),a.push([i.right,i.bottom]),a.push([i.left,i.bottom]),a.push([i.left,i.top]),a.push([i.right,i.top]);break}return a}function jc(e,t){return t?Pn([e.clientX,e.clientY],t):!1}function Mc(e){let t=kc(),n=Qs(),r=Ec(),i=Sc(),a=wc(),[o,s]=H(q({placement:t.orientation()===`horizontal`?`bottom-start`:`right-start`},e),[`open`,`defaultOpen`,`onOpenChange`]),c=0,l=null,u=`right`,[d,f]=w(),[p,m]=w(),[h,g]=w(),[_,v]=w(),[y,b]=w(!0),[x,S]=w(s.placement),[C,T]=w([]),[E,k]=w([]),{DomCollectionProvider:A}=sc({items:E,onItemsChange:k}),j=ns({open:()=>o.open,defaultOpen:()=>o.defaultOpen,onOpenChange:e=>o.onOpenChange?.(e)}),{present:M}=xr({show:()=>t.forceMount()||j.isOpen(),element:()=>_()??null}),N=ei({selectionMode:`none`,dataSource:E}),ee=e=>{b(e),j.open()},te=(e=!1)=>{j.close(),e&&r&&r.close(!0)},ne=e=>{b(e),j.toggle()},re=()=>{let e=_();e&&(pn(e),N.selectionManager().setFocused(!0),N.selectionManager().setFocusedKey(void 0))},ie=()=>{a==null?re():setTimeout(()=>re())},ae=e=>{T(t=>[...t,e]);let t=r?.registerNestedMenu(e);return()=>{T(t=>Wt(t,e)),t?.()}},F=e=>u===l?.side&&jc(e,l?.area),oe=e=>{F(e)&&e.preventDefault()},se=e=>{F(e)||ie()},ce=e=>{F(e)&&e.preventDefault()};Ho({isDisabled:()=>!(r==null&&j.isOpen()&&t.isModal()),targets:()=>[_(),...C()].filter(Boolean)}),D(()=>{let e=_();if(!e||!r)return;let t=r.registerNestedMenu(e);P(()=>{t()})}),D(()=>{r===void 0&&i?.registerMenu(t.value(),[_(),...C()])}),D(()=>{r!==void 0||i===void 0||(i.value()===t.value()?(h()?.focus(),i.autoFocusMenu()&&ee(!0)):te())}),D(()=>{r!==void 0||i===void 0||j.isOpen()&&i.setValue(t.value())}),P(()=>{r===void 0&&i?.unregisterMenu(t.value())});let le={dataset:O(()=>({"data-expanded":j.isOpen()?``:void 0,"data-closed":j.isOpen()?void 0:``})),isOpen:j.isOpen,contentPresent:M,nestedMenus:C,currentPlacement:x,pointerGraceTimeoutId:()=>c,autoFocus:y,listState:()=>N,parentMenuContext:()=>r,triggerRef:h,contentRef:_,triggerId:d,contentId:p,setTriggerRef:g,setContentRef:v,open:ee,close:te,toggle:ne,focusContent:ie,onItemEnter:oe,onItemLeave:se,onTriggerLeave:ce,setPointerDir:e=>u=e,setPointerGraceTimeoutId:e=>c=e,setPointerGraceIntent:e=>l=e,registerNestedMenu:ae,registerItemToParentDomCollection:n?.registerItem,registerTriggerId:yr(f),registerContentId:yr(m)};return B(A,{get children(){return B(Tc.Provider,{value:le,get children(){return B(Ie,{when:a===void 0,get fallback(){return s.children},get children(){return B(Fo,V({anchorRef:h,contentRef:_,onCurrentPlacementChange:S},s))}})}})}})}var Nc=ae();function Pc(){let e=F(Nc);if(e===void 0)throw Error("[kobalte]: `useMenuItemContext` must be used within a `Menu.Item` component");return e}function Fc(e){let t,n=kc(),r=Dc(),[i,a]=H(q({id:n.generateId(`item-${Ne()}`)},e),[`ref`,`textValue`,`disabled`,`closeOnSelect`,`checked`,`indeterminate`,`onSelect`,`onPointerMove`,`onPointerLeave`,`onPointerDown`,`onPointerUp`,`onClick`,`onKeyDown`,`onMouseDown`,`onFocus`]),[o,s]=w(),[c,l]=w(),[u,d]=w(),f=()=>r.listState().selectionManager(),p=()=>a.id,m=()=>f().focusedKey()===p(),h=()=>{i.onSelect?.(),i.closeOnSelect&&setTimeout(()=>{r.close(!0)},1)};cc({getItem:()=>({ref:()=>t,type:`item`,key:p(),textValue:i.textValue??u()?.textContent??t?.textContent??``,disabled:i.disabled??!1})});let g=Zr({key:p,selectionManager:f,shouldSelectOnPressUp:!0,allowsDifferentPressOrigin:!0,disabled:()=>i.disabled},()=>t),_=e=>{dn(e,i.onPointerMove),e.pointerType===`mouse`&&(i.disabled?r.onItemLeave(e):(r.onItemEnter(e),e.defaultPrevented||(pn(e.currentTarget),r.listState().selectionManager().setFocused(!0),r.listState().selectionManager().setFocusedKey(p()))))},v=e=>{dn(e,i.onPointerLeave),e.pointerType===`mouse`&&r.onItemLeave(e)},y=e=>{dn(e,i.onPointerUp),!i.disabled&&e.button===0&&h()},b=e=>{if(dn(e,i.onKeyDown),!e.repeat&&!i.disabled)switch(e.key){case`Enter`:case` `:h();break}},x=O(()=>{if(i.indeterminate)return`mixed`;if(i.checked!=null)return i.checked}),S=O(()=>({"data-indeterminate":i.indeterminate?``:void 0,"data-checked":i.checked&&!i.indeterminate?``:void 0,"data-disabled":i.disabled?``:void 0,"data-highlighted":m()?``:void 0})),C={isChecked:()=>i.checked,dataset:S,setLabelRef:d,generateId:Jt(()=>a.id),registerLabel:yr(s),registerDescription:yr(l)};return B(Nc.Provider,{value:C,get children(){return B(Wn,V({as:`div`,ref(e){var n=Ht(e=>t=e,i.ref);typeof n==`function`&&n(e)},get tabIndex(){return g.tabIndex()},get"aria-checked"(){return x()},get"aria-disabled"(){return i.disabled},get"aria-labelledby"(){return o()},get"aria-describedby"(){return c()},get"data-key"(){return g.dataKey()},get onPointerDown(){return K([i.onPointerDown,g.onPointerDown])},get onPointerUp(){return K([y,g.onPointerUp])},get onClick(){return K([i.onClick,g.onClick])},get onKeyDown(){return K([b,g.onKeyDown])},get onMouseDown(){return K([i.onMouseDown,g.onMouseDown])},get onFocus(){return K([i.onFocus,g.onFocus])},onPointerMove:_,onPointerLeave:v},S,a))}})}function Ic(e){let[t,n]=H(q({closeOnSelect:!1},e),[`checked`,`defaultChecked`,`onChange`,`onSelect`]),r=Js({isSelected:()=>t.checked,defaultIsSelected:()=>t.defaultChecked,onSelectedChange:e=>t.onChange?.(e),isDisabled:()=>n.disabled});return B(Fc,V({role:`menuitemcheckbox`,get checked(){return r.isSelected()},onSelect:()=>{t.onSelect?.(),r.toggle()}},n))}var Lc={next:(e,t)=>e===`ltr`?t===`horizontal`?`ArrowRight`:`ArrowDown`:t===`horizontal`?`ArrowLeft`:`ArrowUp`,previous:(e,t)=>Lc.next(e===`ltr`?`rtl`:`ltr`,t)},Rc={first:e=>e===`horizontal`?`ArrowDown`:`ArrowRight`,last:e=>e===`horizontal`?`ArrowUp`:`ArrowLeft`};function zc(e){let t=kc(),n=Dc(),r=Sc(),{direction:i}=Pr(),[a,o]=H(q({id:t.generateId(`trigger`)},e),[`ref`,`id`,`disabled`,`onPointerDown`,`onClick`,`onKeyDown`,`onMouseOver`,`onFocus`]),s=()=>t.value();r!==void 0&&(s=()=>t.value()??a.id,r.lastValue()===void 0&&r.setLastValue(s));let c=Hn(()=>n.triggerRef(),()=>`button`),l=O(()=>c()===`a`&&n.triggerRef()?.getAttribute(`href`)!=null);D(M(()=>r?.value(),e=>{l()&&e===s()&&n.triggerRef()?.focus()}));let u=()=>{r===void 0?n.toggle(!0):n.isOpen()?r.value()===s()&&r.closeMenu():(r.autoFocusMenu()||r.setAutoFocusMenu(!0),n.open(!1))};return D(()=>P(n.registerTriggerId(a.id))),B(Yn,V({ref(e){var t=Ht(n.setTriggerRef,a.ref);typeof t==`function`&&t(e)},get"data-kb-menu-value-trigger"(){return t.value()},get id(){return a.id},get disabled(){return a.disabled},"aria-haspopup":`true`,get"aria-expanded"(){return n.isOpen()},get"aria-controls"(){return qe(()=>!!n.isOpen())()?n.contentId():void 0},get"data-highlighted"(){return s()!==void 0&&r?.value()===s()?!0:void 0},get tabIndex(){return r===void 0?void 0:r.value()===s()||r.lastValue()===s()?0:-1},onPointerDown:e=>{dn(e,a.onPointerDown),e.currentTarget.dataset.pointerType=e.pointerType,!a.disabled&&e.pointerType!==`touch`&&e.button===0&&u()},onMouseOver:e=>{dn(e,a.onMouseOver),n.triggerRef()?.dataset.pointerType!==`touch`&&!a.disabled&&r!==void 0&&r.value()!==void 0&&r.setValue(s)},onClick:e=>{dn(e,a.onClick),a.disabled||e.currentTarget.dataset.pointerType===`touch`&&u()},onKeyDown:e=>{if(dn(e,a.onKeyDown),!a.disabled){if(l())switch(e.key){case`Enter`:case` `:return}switch(e.key){case`Enter`:case` `:case Rc.first(t.orientation()):e.stopPropagation(),e.preventDefault(),Bn(e.currentTarget),n.open(`first`),r?.setAutoFocusMenu(!0),r?.setValue(s);break;case Rc.last(t.orientation()):e.stopPropagation(),e.preventDefault(),n.open(`last`);break;case Lc.next(i(),t.orientation()):if(r===void 0)break;e.stopPropagation(),e.preventDefault(),r.nextMenu();break;case Lc.previous(i(),t.orientation()):if(r===void 0)break;e.stopPropagation(),e.preventDefault(),r.previousMenu();break}}},onFocus:e=>{dn(e,a.onFocus),r!==void 0&&e.currentTarget.dataset.pointerType!==`touch`&&r.setValue(s)},role:r===void 0?void 0:`menuitem`},()=>n.dataset(),o))}function Bc(e){let t,n=kc(),r=Dc(),i=Sc(),a=wc(),{direction:o}=Pr(),[s,c]=H(q({id:n.generateId(`content-${Ne()}`)},e),[`ref`,`id`,`style`,`onOpenAutoFocus`,`onCloseAutoFocus`,`onEscapeKeyDown`,`onFocusOutside`,`onPointerEnter`,`onPointerMove`,`onKeyDown`,`onMouseDown`,`onFocusIn`,`onFocusOut`]),l=0,u=()=>r.parentMenuContext()==null&&i===void 0&&n.isModal(),d=fi({selectionManager:r.listState().selectionManager,collection:r.listState().collection,autoFocus:r.autoFocus,deferAutoFocus:!0,shouldFocusWrap:!0,disallowTypeAhead:()=>!r.listState().selectionManager().isFocused(),orientation:()=>n.orientation()===`horizontal`?`vertical`:`horizontal`},()=>t);Bo({trapFocus:()=>u()&&r.isOpen(),onMountAutoFocus:e=>{i===void 0&&s.onOpenAutoFocus?.(e)},onUnmountAutoFocus:s.onCloseAutoFocus},()=>t);let f=e=>{if(Yt(e.currentTarget,e.target)&&(e.key===`Tab`&&r.isOpen()&&e.preventDefault(),i!==void 0&&e.currentTarget.getAttribute(`aria-haspopup`)!==`true`))switch(e.key){case Lc.next(o(),n.orientation()):e.stopPropagation(),e.preventDefault(),r.close(!0),i.setAutoFocusMenu(!0),i.nextMenu();break;case Lc.previous(o(),n.orientation()):if(e.currentTarget.hasAttribute(`data-closed`))break;e.stopPropagation(),e.preventDefault(),r.close(!0),i.setAutoFocusMenu(!0),i.previousMenu();break}},p=e=>{s.onEscapeKeyDown?.(e),i?.setAutoFocusMenu(!1),r.close(!0)},m=e=>{s.onFocusOutside?.(e),n.isModal()&&e.preventDefault()},h=e=>{dn(e,s.onPointerEnter),r.isOpen()&&(r.parentMenuContext()?.listState().selectionManager().setFocused(!1),r.parentMenuContext()?.listState().selectionManager().setFocusedKey(void 0))},g=e=>{if(dn(e,s.onPointerMove),e.pointerType!==`mouse`)return;let t=e.target,n=l!==e.clientX;Yt(e.currentTarget,t)&&n&&(r.setPointerDir(e.clientX>l?`right`:`left`),l=e.clientX)};D(()=>P(r.registerContentId(s.id))),P(()=>r.setContentRef(void 0));let _={ref:Ht(e=>{r.setContentRef(e),t=e},s.ref),role:`menu`,get id(){return s.id},get tabIndex(){return d.tabIndex()},get"aria-labelledby"(){return r.triggerId()},onKeyDown:K([s.onKeyDown,d.onKeyDown,f]),onMouseDown:K([s.onMouseDown,d.onMouseDown]),onFocusIn:K([s.onFocusIn,d.onFocusIn]),onFocusOut:K([s.onFocusOut,d.onFocusOut]),onPointerEnter:h,onPointerMove:g,get"data-orientation"(){return n.orientation()}};return B(Ie,{get when(){return r.contentPresent()},get children(){return B(Ie,{get when(){return a===void 0||r.parentMenuContext()!=null},get fallback(){return B(Wn,V({as:`div`},()=>r.dataset(),_,c))},get children(){return B(Fo.Positioner,{get children(){return B(ts,V({get disableOutsidePointerEvents(){return qe(()=>!!u())()&&r.isOpen()},get excludedElements(){return[r.triggerRef]},bypassTopMostLayerCheck:!0,get style(){return Vt({"--kb-menu-content-transform-origin":`var(--kb-popper-content-transform-origin)`,position:`relative`},s.style)},onEscapeKeyDown:p,onFocusOutside:m,get onDismiss(){return r.close}},()=>r.dataset(),_,c))}})}})}})}function Vc(e){let t,n=kc(),r=Dc(),[i,a]=H(e,[`ref`]);return xs({element:()=>t??null,enabled:()=>r.contentPresent()&&n.preventScroll()}),B(Bc,V({ref(e){var n=Ht(e=>{t=e},i.ref);typeof n==`function`&&n(e)}},a))}var Hc=ae();function Uc(){let e=F(Hc);if(e===void 0)throw Error("[kobalte]: `useMenuGroupContext` must be used within a `Menu.Group` component");return e}function Wc(e){let t=q({id:kc().generateId(`group-${Ne()}`)},e),[n,r]=w(),i={generateId:Jt(()=>t.id),registerLabelId:yr(r)};return B(Hc.Provider,{value:i,get children(){return B(Wn,V({as:`div`,role:`group`,get"aria-labelledby"(){return n()}},t))}})}function Gc(e){let t=Uc(),[n,r]=H(q({id:t.generateId(`label`)},e),[`id`]);return D(()=>P(t.registerLabelId(n.id))),B(Wn,V({as:`span`,get id(){return n.id},"aria-hidden":`true`},r))}function Kc(e){let t=Dc();return B(Wn,V({as:`span`,"aria-hidden":`true`},()=>t.dataset(),q({children:`▼`},e)))}function qc(e){return B(Fc,V({role:`menuitem`,closeOnSelect:!0},e))}function Jc(e){let t=Pc(),[n,r]=H(q({id:t.generateId(`description`)},e),[`id`]);return D(()=>P(t.registerDescription(n.id))),B(Wn,V({as:`div`,get id(){return n.id}},()=>t.dataset(),r))}function Yc(e){let t=Pc(),[n,r]=H(q({id:t.generateId(`indicator`)},e),[`forceMount`]);return B(Ie,{get when(){return n.forceMount||t.isChecked()},get children(){return B(Wn,V({as:`div`},()=>t.dataset(),r))}})}function Xc(e){let t=Pc(),[n,r]=H(q({id:t.generateId(`label`)},e),[`ref`,`id`]);return D(()=>P(t.registerLabel(n.id))),B(Wn,V({as:`div`,ref(e){var r=Ht(t.setLabelRef,n.ref);typeof r==`function`&&r(e)},get id(){return n.id}},()=>t.dataset(),r))}function Zc(e){let t=Dc();return B(Ie,{get when(){return t.contentPresent()},get children(){return B(St,e)}})}var Qc=ae();function $c(){let e=F(Qc);if(e===void 0)throw Error("[kobalte]: `useMenuRadioGroupContext` must be used within a `Menu.RadioGroup` component");return e}function el(e){let[t,n]=H(q({id:kc().generateId(`radiogroup-${Ne()}`)},e),[`value`,`defaultValue`,`onChange`,`disabled`]),[r,i]=Lr({value:()=>t.value,defaultValue:()=>t.defaultValue,onChange:e=>t.onChange?.(e)});return B(Qc.Provider,{value:{isDisabled:()=>t.disabled,isSelectedValue:e=>e===r(),setSelectedValue:e=>i(e)},get children(){return B(Wc,n)}})}function tl(e){let t=$c(),[n,r]=H(q({closeOnSelect:!1},e),[`value`,`onSelect`]);return B(Fc,V({role:`menuitemradio`,get checked(){return t.isSelectedValue(n.value)},onSelect:()=>{n.onSelect?.(),t.setSelectedValue(n.value)}},r))}function nl(e){let t=Sc(),[n,r]=H(q({id:`menu-${Ne()}`,modal:!0},e),[`id`,`modal`,`preventScroll`,`forceMount`,`open`,`defaultOpen`,`onOpenChange`,`value`,`orientation`]),i=ns({open:()=>n.open,defaultOpen:()=>n.defaultOpen,onOpenChange:e=>n.onOpenChange?.(e)}),a={isModal:()=>n.modal??!0,preventScroll:()=>n.preventScroll??a.isModal(),forceMount:()=>n.forceMount??!1,generateId:Jt(()=>n.id),value:()=>n.value,orientation:()=>n.orientation??t?.orientation()??`horizontal`};return B(Oc.Provider,{value:a,get children(){return B(Mc,V({get open(){return i.isOpen()},get onOpenChange(){return i.setIsOpen}},r))}})}function rl(e){let{direction:t}=Pr();return B(Mc,V({get placement(){return t()===`rtl`?`left-start`:`right-start`},flip:!0},e))}var il={close:(e,t)=>e===`ltr`?[t===`horizontal`?`ArrowLeft`:`ArrowUp`]:[t===`horizontal`?`ArrowRight`:`ArrowDown`]};function al(e){let t=Dc(),n=kc(),[r,i]=H(e,[`onFocusOutside`,`onKeyDown`]),{direction:a}=Pr();return B(Bc,V({onOpenAutoFocus:e=>{e.preventDefault()},onCloseAutoFocus:e=>{e.preventDefault()},onFocusOutside:e=>{r.onFocusOutside?.(e);let n=e.target;Yt(t.triggerRef(),n)||t.close()},onKeyDown:e=>{dn(e,r.onKeyDown);let i=Yt(e.currentTarget,e.target),o=il.close(a(),n.orientation()).includes(e.key),s=t.parentMenuContext()!=null;i&&o&&s&&(t.close(),pn(t.triggerRef()))}},i))}var ol=[`Enter`,` `],sl={open:(e,t)=>e===`ltr`?[...ol,t===`horizontal`?`ArrowRight`:`ArrowDown`]:[...ol,t===`horizontal`?`ArrowLeft`:`ArrowUp`]};function cl(e){let t,n=kc(),r=Dc(),[i,a]=H(q({id:n.generateId(`sub-trigger-${Ne()}`)},e),[`ref`,`id`,`textValue`,`disabled`,`onPointerMove`,`onPointerLeave`,`onPointerDown`,`onPointerUp`,`onClick`,`onKeyDown`,`onMouseDown`,`onFocus`]),o=null,s=()=>{o&&window.clearTimeout(o),o=null},{direction:c}=Pr(),l=()=>i.id,u=()=>{let e=r.parentMenuContext();if(e==null)throw Error("[kobalte]: `Menu.SubTrigger` must be used within a `Menu.Sub` component");return e.listState().selectionManager()},d=()=>r.listState().collection(),f=()=>u().focusedKey()===l(),p=Zr({key:l,selectionManager:u,shouldSelectOnPressUp:!0,allowsDifferentPressOrigin:!0,disabled:()=>i.disabled},()=>t),m=e=>{dn(e,i.onClick),!r.isOpen()&&!i.disabled&&r.open(!0)},h=e=>{if(dn(e,i.onPointerMove),e.pointerType!==`mouse`)return;let t=r.parentMenuContext();if(t?.onItemEnter(e),!e.defaultPrevented){if(i.disabled){t?.onItemLeave(e);return}!r.isOpen()&&!o&&(r.parentMenuContext()?.setPointerGraceIntent(null),o=window.setTimeout(()=>{r.open(!1),s()},100)),t?.onItemEnter(e),e.defaultPrevented||(r.listState().selectionManager().isFocused()&&(r.listState().selectionManager().setFocused(!1),r.listState().selectionManager().setFocusedKey(void 0)),pn(e.currentTarget),t?.listState().selectionManager().setFocused(!0),t?.listState().selectionManager().setFocusedKey(l()))}},g=e=>{if(dn(e,i.onPointerLeave),e.pointerType!==`mouse`)return;s();let t=r.parentMenuContext(),n=r.contentRef();if(n){t?.setPointerGraceIntent({area:Ac(r.currentPlacement(),e,n),side:r.currentPlacement().split(`-`)[0]}),window.clearTimeout(t?.pointerGraceTimeoutId());let i=window.setTimeout(()=>{t?.setPointerGraceIntent(null)},300);t?.setPointerGraceTimeoutId(i)}else{if(t?.onTriggerLeave(e),e.defaultPrevented)return;t?.setPointerGraceIntent(null)}t?.onItemLeave(e)},_=e=>{dn(e,i.onKeyDown),!e.repeat&&(i.disabled||sl.open(c(),n.orientation()).includes(e.key)&&(e.stopPropagation(),e.preventDefault(),u().setFocused(!1),u().setFocusedKey(void 0),r.isOpen()||r.open(`first`),r.focusContent(),r.listState().selectionManager().setFocused(!0),r.listState().selectionManager().setFocusedKey(d().getFirstKey())))};return D(()=>{if(r.registerItemToParentDomCollection==null)throw Error("[kobalte]: `Menu.SubTrigger` must be used within a `Menu.Sub` component");P(r.registerItemToParentDomCollection({ref:()=>t,type:`item`,key:l(),textValue:i.textValue??t?.textContent??``,disabled:i.disabled??!1}))}),D(M(()=>r.parentMenuContext()?.pointerGraceTimeoutId(),e=>{P(()=>{window.clearTimeout(e),r.parentMenuContext()?.setPointerGraceIntent(null)})})),D(()=>P(r.registerTriggerId(i.id))),P(()=>{s()}),B(Wn,V({as:`div`,ref(e){var n=Ht(e=>{r.setTriggerRef(e),t=e},i.ref);typeof n==`function`&&n(e)},get id(){return i.id},role:`menuitem`,get tabIndex(){return p.tabIndex()},"aria-haspopup":`true`,get"aria-expanded"(){return r.isOpen()},get"aria-controls"(){return qe(()=>!!r.isOpen())()?r.contentId():void 0},get"aria-disabled"(){return i.disabled},get"data-key"(){return p.dataKey()},get"data-highlighted"(){return f()?``:void 0},get"data-disabled"(){return i.disabled?``:void 0},get onPointerDown(){return K([i.onPointerDown,p.onPointerDown])},get onPointerUp(){return K([i.onPointerUp,p.onPointerUp])},get onClick(){return K([m,p.onClick])},get onKeyDown(){return K([_,p.onKeyDown])},get onMouseDown(){return K([i.onMouseDown,p.onMouseDown])},get onFocus(){return K([i.onFocus,p.onFocus])},onPointerMove:h,onPointerLeave:g},()=>r.dataset(),a))}Kn({},{Arrow:()=>Eo,CheckboxItem:()=>Ic,Content:()=>ll,DropdownMenu:()=>dl,Group:()=>Wc,GroupLabel:()=>Gc,Icon:()=>Kc,Item:()=>qc,ItemDescription:()=>Jc,ItemIndicator:()=>Yc,ItemLabel:()=>Xc,Portal:()=>Zc,RadioGroup:()=>el,RadioItem:()=>tl,Root:()=>ul,Separator:()=>yc,Sub:()=>rl,SubContent:()=>al,SubTrigger:()=>cl,Trigger:()=>zc});function ll(e){let t=kc(),n=Dc(),[r,i]=H(e,[`onCloseAutoFocus`,`onInteractOutside`]),a=!1;return B(Vc,V({onCloseAutoFocus:e=>{r.onCloseAutoFocus?.(e),a||pn(n.triggerRef()),a=!1,e.preventDefault()},onInteractOutside:e=>{r.onInteractOutside?.(e),(!t.isModal()||e.detail.isContextMenu)&&(a=!0)}},i))}function ul(e){return B(nl,q({id:`dropdownmenu-${Ne()}`},e))}var dl=Object.assign(ul,{Arrow:Eo,CheckboxItem:Ic,Content:ll,Group:Wc,GroupLabel:Gc,Icon:Kc,Item:qc,ItemDescription:Jc,ItemIndicator:Yc,ItemLabel:Xc,Portal:Zc,RadioGroup:el,RadioItem:tl,Separator:yc,Sub:rl,SubContent:al,SubTrigger:cl,Trigger:zc});Kn({},{CloseButton:()=>ml,Content:()=>hl,Description:()=>gl,Dialog:()=>Cl,Overlay:()=>_l,Portal:()=>vl,Root:()=>bl,Title:()=>xl,Trigger:()=>Sl,useDialogContext:()=>pl});var fl=ae();function pl(){let e=F(fl);if(e===void 0)throw Error("[kobalte]: `useDialogContext` must be used within a `Dialog` component");return e}function ml(e){let t=pl(),[n,r]=H(e,[`aria-label`,`onClick`]);return B(Yn,V({get"aria-label"(){return n[`aria-label`]||t.translations().dismiss},onClick:e=>{dn(e,n.onClick),t.close()}},r))}function hl(e){let t,n=pl(),[r,i]=H(q({id:n.generateId(`content`)},e),[`ref`,`onOpenAutoFocus`,`onCloseAutoFocus`,`onPointerDownOutside`,`onFocusOutside`,`onInteractOutside`]),a=!1,o=!1,s=e=>{r.onPointerDownOutside?.(e),n.modal()&&e.detail.isContextMenu&&e.preventDefault()},c=e=>{r.onFocusOutside?.(e),n.modal()&&e.preventDefault()},l=e=>{r.onInteractOutside?.(e),!n.modal()&&(e.defaultPrevented||(a=!0,e.detail.originalEvent.type===`pointerdown`&&(o=!0)),Yt(n.triggerRef(),e.target)&&e.preventDefault(),e.detail.originalEvent.type===`focusin`&&o&&e.preventDefault())};return Ho({isDisabled:()=>!(n.isOpen()&&n.modal()),targets:()=>t?[t]:[]}),xs({element:()=>t??null,enabled:()=>n.contentPresent()&&n.preventScroll()}),Bo({trapFocus:()=>n.isOpen()&&n.modal(),onMountAutoFocus:r.onOpenAutoFocus,onUnmountAutoFocus:e=>{r.onCloseAutoFocus?.(e),n.modal()?(e.preventDefault(),pn(n.triggerRef())):(e.defaultPrevented||(a||pn(n.triggerRef()),e.preventDefault()),a=!1,o=!1)}},()=>t),D(()=>P(n.registerContentId(i.id))),B(Ie,{get when(){return n.contentPresent()},get children(){return B(ts,V({ref(e){var i=Ht(e=>{n.setContentRef(e),t=e},r.ref);typeof i==`function`&&i(e)},role:`dialog`,tabIndex:-1,get disableOutsidePointerEvents(){return qe(()=>!!n.modal())()&&n.isOpen()},get excludedElements(){return[n.triggerRef]},get"aria-labelledby"(){return n.titleId()},get"aria-describedby"(){return n.descriptionId()},get"data-expanded"(){return n.isOpen()?``:void 0},get"data-closed"(){return n.isOpen()?void 0:``},onPointerDownOutside:s,onFocusOutside:c,onInteractOutside:l,get onDismiss(){return n.close}},i))}})}function gl(e){let t=pl(),[n,r]=H(q({id:t.generateId(`description`)},e),[`id`]);return D(()=>P(t.registerDescriptionId(n.id))),B(Wn,V({as:`p`,get id(){return n.id}},r))}function _l(e){let t=pl(),[n,r]=H(e,[`ref`,`style`,`onPointerDown`]),i=e=>{dn(e,n.onPointerDown),e.target===e.currentTarget&&e.preventDefault()};return B(Ie,{get when(){return t.overlayPresent()},get children(){return B(Wn,V({as:`div`,ref(e){var r=Ht(t.setOverlayRef,n.ref);typeof r==`function`&&r(e)},get style(){return Vt({"pointer-events":`auto`},n.style)},get"data-expanded"(){return t.isOpen()?``:void 0},get"data-closed"(){return t.isOpen()?void 0:``},onPointerDown:i},r))}})}function vl(e){let t=pl();return B(Ie,{get when(){return t.contentPresent()||t.overlayPresent()},get children(){return B(St,e)}})}var yl={dismiss:`Dismiss`};function bl(e){let t=q({id:`dialog-${Ne()}`,modal:!0,translations:yl},e),[n,r]=w(),[i,a]=w(),[o,s]=w(),[c,l]=w(),[u,d]=w(),[f,p]=w(),m=ns({open:()=>t.open,defaultOpen:()=>t.defaultOpen,onOpenChange:e=>t.onOpenChange?.(e)}),h=()=>t.forceMount||m.isOpen(),{present:g}=xr({show:h,element:()=>c()??null}),{present:_}=xr({show:h,element:()=>u()??null}),v={translations:()=>t.translations??yl,isOpen:m.isOpen,modal:()=>t.modal??!0,preventScroll:()=>t.preventScroll??v.modal(),contentId:n,titleId:i,descriptionId:o,triggerRef:f,overlayRef:c,setOverlayRef:l,contentRef:u,setContentRef:d,overlayPresent:g,contentPresent:_,close:m.close,toggle:m.toggle,setTriggerRef:p,generateId:Jt(()=>t.id),registerContentId:yr(r),registerTitleId:yr(a),registerDescriptionId:yr(s)};return B(fl.Provider,{value:v,get children(){return t.children}})}function xl(e){let t=pl(),[n,r]=H(q({id:t.generateId(`title`)},e),[`id`]);return D(()=>P(t.registerTitleId(n.id))),B(Wn,V({as:`h2`,get id(){return n.id}},r))}function Sl(e){let t=pl(),[n,r]=H(e,[`ref`,`onClick`]);return B(Yn,V({ref(e){var r=Ht(t.setTriggerRef,n.ref);typeof r==`function`&&r(e)},"aria-haspopup":`dialog`,get"aria-expanded"(){return t.isOpen()},get"aria-controls"(){return qe(()=>!!t.isOpen())()?t.contentId():void 0},get"data-expanded"(){return t.isOpen()?``:void 0},get"data-closed"(){return t.isOpen()?void 0:``},onClick:e=>{dn(e,n.onClick),t.toggle()}},r))}var Cl=Object.assign(bl,{CloseButton:ml,Content:hl,Description:gl,Overlay:_l,Portal:vl,Title:xl,Trigger:Sl}),wl=U(`<div hidden data-dialog-retained-content>`),Tl=U(`<header class=br-dialog-window__header><div class=br-dialog-window__heading><div class=br-dialog-window__title-row></div></div><div class=br-dialog-window__header-actions>`),El=U(`<div>`),Dl=U(`<footer class=br-dialog-window__footer>`),Ol=U(`<div class=br-dialog-positioner>`);function kl(e){let t=e.titleId??`dialog-title-${Ne()}`,n=e.descriptionId??`dialog-description-${Ne()}`,r=e.keepContentMounted?oe(()=>e.children):void 0;r?.();let i=oe(()=>e.footer),a,o,s,c=()=>{e.closeDisabled||e.onClose()};return[B(Ie,{when:r,get children(){var t=wl();return W(t,B(Ie,{get when(){return!(e.open??!0)},get children(){return r?.()}})),t}}),B(Cl,{get open(){return e.open??!0},modal:!0,onOpenChange:e=>{e||c()},get children(){return B(Cl.Portal,{get children(){return[B(Cl.Overlay,{class:`br-overlay`}),(()=>{var c=Ol();return W(c,B(Cl.Content,{ref:t=>{a=t,e.ref?.(t)},get id(){return e.id},get class(){return`br-dialog br-dialog-window ${e.class??``}`},get"data-size"(){return e.size??`medium`},get"data-fill"(){return e.fill?``:void 0},get role(){return e.role??`dialog`},"aria-modal":`true`,"aria-labelledby":t,get"aria-describedby"(){return e.description?n:void 0},onOpenAutoFocus:t=>{s=document.activeElement instanceof HTMLElement?document.activeElement:void 0,t.preventDefault(),queueMicrotask(()=>{a?.isConnected&&(e.open??!0)&&((e.initialFocus?.()??o)?.focus({preventScroll:!0}),e.onOpenAutoFocus?.())})},onCloseAutoFocus:t=>{t.preventDefault(),e.restoreFocus!==!1&&queueMicrotask(()=>{e.onCloseAutoFocus?e.onCloseAutoFocus():s?.isConnected&&s.focus({preventScroll:!0})})},onPointerDownOutside:t=>{(e.closeDisabled||e.dismissOnOutside===!1)&&t.preventDefault()},onEscapeKeyDown:t=>{e.closeDisabled&&t.preventDefault()},get children(){return[(()=>{var r=Tl(),i=r.firstChild,a=i.firstChild,s=i.nextSibling;return W(a,B(Cl.Title,{id:t,class:`br-dialog-window__title`,tabIndex:-1,get children(){return e.title}}),null),W(a,()=>e.titleAccessory,null),W(i,B(Ie,{get when(){return e.description},get children(){return B(Cl.Description,{id:n,class:`br-dialog-window__description`,get children(){return e.description}})}}),null),W(s,()=>e.headerActions,null),W(s,B(Cl.CloseButton,{as:Zn,variant:`quiet`,class:`br-icon-button br-dialog-window__close`,ref(e){var t=o;typeof t==`function`?t(e):o=e},get"aria-label"(){return e.closeLabel??`Close`},get disabled(){return e.closeDisabled},get children(){return B(tr,{name:`close`})}}),null),r})(),(()=>{var t=El();return W(t,()=>r?r():e.children),E(()=>tt(t,`br-dialog-window__body ${e.bodyClass??``}`)),t})(),B(Ie,{get when(){return i()},get children(){var e=Dl();return W(e,i),e}})]}})),c})()]}})}})]}var Al=new Uint32Array([1116352408,1899447441,3049323471,3921009573,961987163,1508970993,2453635748,2870763221,3624381080,310598401,607225278,1426881987,1925078388,2162078206,2614888103,3248222580,3835390401,4022224774,264347078,604807628,770255983,1249150122,1555081692,1996064986,2554220882,2821834349,2952996808,3210313671,3336571891,3584528711,113926993,338241895,666307205,773529912,1294757372,1396182291,1695183700,1986661051,2177026350,2456956037,2730485921,2820302411,3259730800,3345764771,3516065817,3600352804,4094571909,275423344,430227734,506948616,659060556,883997877,958139571,1322822218,1537002063,1747873779,1955562222,2024104815,2227730452,2361852424,2428436474,2756734187,3204031479,3329325298]),jl=(e,t)=>e>>>t|e<<32-t;function Ml(e,t,n,r){for(let e=0;e<16;e+=1){let i=r+e*4;t[e]=n[i]<<24|n[i+1]<<16|n[i+2]<<8|n[i+3]}for(let e=16;e<64;e+=1){let n=t[e-15],r=t[e-2],i=jl(n,7)^jl(n,18)^n>>>3,a=jl(r,17)^jl(r,19)^r>>>10;t[e]=t[e-16]+i+t[e-7]+a|0}let i=e[0],a=e[1],o=e[2],s=e[3],c=e[4],l=e[5],u=e[6],d=e[7];for(let e=0;e<64;e+=1){let n=d+(jl(c,6)^jl(c,11)^jl(c,25))+(c&l^~c&u)+Al[e]+t[e]|0,r=(jl(i,2)^jl(i,13)^jl(i,22))+(i&a^i&o^a&o)|0;d=u,u=l,l=c,c=s+n|0,s=o,o=a,a=i,i=n+r|0}e[0]+=i,e[1]+=a,e[2]+=o,e[3]+=s,e[4]+=c,e[5]+=l,e[6]+=u,e[7]+=d}function Nl(e){let t=new Uint32Array([1779033703,3144134277,1013904242,2773480762,1359893119,2600822924,528734635,1541459225]),n=new Uint32Array(64),r=Math.floor(e.length/64)*64;for(let i=0;i<r;i+=64)Ml(t,n,e,i);let i=e.length-r,a=new Uint8Array(i<56?64:128);a.set(e.subarray(r)),a[i]=128;let o=new DataView(a.buffer);o.setUint32(a.length-8,Math.floor(e.length/536870912)),o.setUint32(a.length-4,e.length*8>>>0);for(let e=0;e<a.length;e+=64)Ml(t,n,a,e);let s=new Uint8Array(32),c=new DataView(s.buffer);for(let e=0;e<8;e+=1)c.setUint32(e*4,t[e]);return s}var Pl=class extends Error{};async function Fl(e){let t=globalThis.crypto?.subtle;return t?new Uint8Array(await t.digest(`SHA-256`,e)):Nl(e)}async function Il(e,t){let n=await Fl(e);if(t&&e.byteLength>=512){let t=await Rl(e,new CompressionStream(`deflate`),2**53-1);if(t.byteLength<e.byteLength)return{stored:t,flags:1,rawLength:e.byteLength,sha256:n}}return{stored:e,flags:0,rawLength:e.byteLength,sha256:n}}async function Ll(e,t,n,r,i){if(!Number.isSafeInteger(n)||n<0||n>i)throw new Pl(`The chunk is larger than this release can read.`);if(r.byteLength!==32)throw new Pl(`The chunk digest is malformed.`);let a;if(a=t&1?await Rl(e,new DecompressionStream(`deflate`),n):e,a.byteLength!==n)throw new Pl(`The chunk length does not match its header.`);if(!(await Fl(a)).every((e,t)=>e===r[t]))throw new Pl(`The chunk failed its integrity check.`);return a}async function Rl(e,t,n){let r=new ReadableStream({start(t){t.enqueue(e),t.close()}}).pipeThrough(t).getReader(),i=[],a=0;try{for(;;){let{value:e,done:t}=await r.read();if(t)break;if(a+=e.byteLength,a>n)throw new Pl(`The chunk expands beyond its declared length.`);i.push(e)}}catch(e){throw await r.cancel().catch(()=>void 0),e instanceof Pl?e:new Pl(`The chunk could not be decompressed.`)}let o=new Uint8Array(a),s=0;for(let e of i)o.set(e,s),s+=e.byteLength;return o}var zl={"payload.encode":e=>Il(e.raw,e.compress),"payload.decode":e=>Ll(e.stored,e.flags,e.rawLength,e.sha256,e.maxRawLength),"probe.capabilities":async()=>{let e=globalThis;return{secureContext:e.isSecureContext===!0,webCrypto:!!e.crypto?.subtle,webGpu:!!e.navigator?.gpu,compression:typeof CompressionStream==`function`,offscreenCanvas:typeof OffscreenCanvas==`function`}}};function Bl(e){let t=new Set,n=e=>{if(ArrayBuffer.isView(e))e.buffer instanceof ArrayBuffer&&t.add(e.buffer);else if(e instanceof ArrayBuffer)t.add(e);else if(e&&typeof e==`object`)for(let t of Object.values(e))n(t)};return n(e),[...t]}var Vl=`shumbark.compute.v1`,Hl=class{createWorker;#e;#t;#n=`idle`;#r=``;#i=1;#a=new Map;constructor(e){this.createWorker=e}get mode(){return this.#n}get reason(){return this.#r}async run(e,t){let n=await this.#o();if(!n)return zl[e](t);let r=this.#i++;return new Promise((i,a)=>{this.#a.set(r,{resolve:i,reject:a});try{n.postMessage({protocol:Vl,id:r,kernel:e,input:t},Bl(t))}catch(e){this.#a.delete(r),a(e instanceof Error?e:Error(`The worker refused the calculation.`))}})}dispose(){this.#u(`The Studio closed.`),this.#e?.terminate(),this.#e=void 0}async#o(){if(this.#n!==`in-thread`){if(this.#e)return this.#e;if(!this.createWorker){this.#l(`This host provides no worker.`);return}return this.#t??=this.createWorker().then(e=>(e.onmessage=e=>this.#s(e.data),e.onerror=e=>{e.preventDefault(),this.#c(`The compute worker stopped with an error.`)},e.onmessageerror=()=>this.#c(`The compute worker sent an unreadable message.`),this.#e=e,this.#n=`worker`,e),e=>{this.#l(e instanceof Error?`The worker could not start: ${e.message}`:`The worker could not start.`)}),this.#t}}#s(e){if(!e||e.protocol!==`shumbark.compute.v1`)return;let t=this.#a.get(e.id);t&&(this.#a.delete(e.id),e.ok?t.resolve(e.output):t.reject(Error(e.message)))}#c(e){this.#e?.terminate(),this.#e=void 0,this.#u(e),this.#l(e)}#l(e){this.#n=`in-thread`,this.#r=e}#u(e){for(let t of this.#a.values())t.reject(Error(e));this.#a.clear()}},Ul=`0.0.4`,Wl=`Shumbark Studio 3D`,Gl=U(`<table class=sb-info-table><caption class=sb-visually-hidden></caption><tbody>`),Kl=U(`<tr><th scope=row></th><td>`),ql=U(`<p role=status>Running the checks…`),Jl=U(`<p role=alert>The checks could not run.`),Yl=U(`<p class=sb-dialog-note>Click a viewport first so the Studio receives the keys.`),Xl=U(`<p><strong></strong> <!>, an R&D preview.`),Zl=U(`<p>Named after Šumbark, a district of Havířov in the Czech Republic, where its author learned programming and OpenGL.`),Ql=U(`<p>Scenes are .shumbark files on your computer. Each file action is confirmed in Branespace, and nothing is stored in Branespace.`),$l=U(`<p class=sb-dialog-note>First-party code is AGPL-3.0-only. Bundled libraries (three.js, SolidJS, Kobalte and the Branespace UIKit) keep their own licences.`),eu=U(`<p> has changes that are not saved. They will be lost.`);function tu(e){return(()=>{var t=Gl(),n=t.firstChild,r=n.nextSibling;return W(n,()=>e.caption),W(r,B(Fe,{get each(){return e.rows},children:e=>(()=>{var t=Kl(),n=t.firstChild,r=n.nextSibling;return W(n,()=>e.label),W(r,()=>e.value),t})()})),t})()}var nu=e=>B(Zn,{variant:`primary`,onClick:()=>e(),children:`Close`});function ru(e){let[t]=A(()=>e.run());return B(kl,{title:`System Check`,size:`medium`,get onClose(){return e.onClose},get footer(){return nu(e.onClose)},get children(){return B(Ie,{get when(){return!t.loading},get fallback(){return ql()},get children(){return B(Ie,{get when(){return t()},get fallback(){return Jl()},children:e=>B(tu,{get rows(){return e()},caption:`System check results`})})}})}})}function iu(e){return B(kl,{title:`Keyboard Shortcuts`,size:`small`,get onClose(){return e.onClose},get footer(){return nu(e.onClose)},get children(){return[B(tu,{get rows(){return e.rows},caption:`Keyboard shortcuts`}),Yl()]}})}function au(e){return B(kl,{title:`About ${Wl}`,size:`small`,get onClose(){return e.onClose},get footer(){return nu(e.onClose)},get children(){return[(()=>{var e=Xl(),t=e.firstChild,n=t.nextSibling.nextSibling;return n.nextSibling,W(t,Wl),W(e,Ul,n),e})(),Zl(),Ql(),$l()]}})}function ou(e){return B(kl,{title:`Discard unsaved changes?`,size:`small`,role:`alertdialog`,get onClose(){return e.onClose},get footer(){return[B(Zn,{variant:`secondary`,onClick:()=>e.onClose(),children:`Keep Editing`}),B(Zn,{variant:`danger`,onClick:()=>e.onDiscard(),children:`Discard Changes`})]},get children(){var t=eu(),n=t.firstChild;return W(t,()=>e.documentLabel,n),t}})}var su=class extends Error{},cu=1e7,lu=36e3,uu=(e,t,n,r=!1)=>({key:e,label:t,type:`length`,default:n,min:r?-1e7:0,max:cu}),du=(e,t,n,r,i)=>({key:e,label:t,type:`integer`,default:n,min:r,max:i}),fu=(e,t,n)=>({key:e,label:t,type:`boolean`,default:n}),pu=(e,t,n)=>({key:e,label:t,type:`angle`,default:n,min:-36e3,max:lu}),mu=(e,t,n,r,i)=>({key:e,label:t,type:`number`,default:n,min:r,max:i}),hu=(e,t,n,r)=>({key:e,label:t,type:`choice`,default:r,options:n});function gu(e,t){if(e.type===`boolean`)return typeof t==`boolean`?t:!!e.default;if(e.type===`choice`)return e.options?.some(([e])=>e===t)?t:e.default;if(typeof t!=`number`||!Number.isFinite(t))return e.default;let n=e.type===`integer`?Math.round(t):t;return Math.min(e.max??1/0,Math.max(e.min??-1/0,n))}function _u(e,t){let n={};for(let r of e){let e=t[r.key];if(e===void 0){n[r.key]=r.default;continue}let i=gu(r,e);if(i!==e)throw new su(`The parameter ${r.key} is out of range.`);n[r.key]=i}let r=new Set(e.map(e=>e.key));return{params:n,extra:Object.fromEntries(Object.entries(t).filter(([e])=>!r.has(e)))}}var vu=e=>Object.fromEntries(e.map(e=>[e.key,e.default])),J=(e,t)=>{let n=e[t];return typeof n==`number`?n:0},yu=(e,t)=>e[t]===!0,bu=(e,t)=>{let n=e[t];return typeof n==`string`?n:``},xu=class{#e=[];#t=[0];#n=[];#r=[];vertex(e,t,n){return this.#e.push(e,t,n),this.#e.length/3-1}face(e,t){let n=e.filter((t,n)=>t!==e[(n+e.length-1)%e.length]);n.length<3||(this.#n.push(...n),this.#t.push(this.#n.length),this.#r.push(t>>>0))}build(){return{positions:new Float32Array(this.#e),faceStarts:new Uint32Array(this.#t),faceVertices:new Uint32Array(this.#n),smoothing:new Uint32Array(this.#r)}}},Su=e=>e.faceStarts.length-1,Cu=e=>e.positions.length/3;function wu(e,t){let{positions:n,faceStarts:r,faceVertices:i}=e,a=0,o=0,s=0,c=r[t],l=r[t+1];for(let e=c;e<l;e+=1){let t=i[e]*3,r=i[e+1===l?c:e+1]*3;a+=(n[t+1]-n[r+1])*(n[t+2]+n[r+2]),o+=(n[t+2]-n[r+2])*(n[t]+n[r]),s+=(n[t]-n[r])*(n[t+1]+n[r+1])}return[a,o,s]}function Tu(e){let{faceStarts:t}=e,n=0;for(let r=0;r<Su(e);r+=1)n+=t[r+1]-t[r]-2;let r=new Uint32Array(n*3),i=0;for(let n=0;n<Su(e);n+=1){let e=t[n];for(let a=e+1;a<t[n+1]-1;a+=1)r[i++]=e,r[i++]=a,r[i++]=a+1}return r}function Eu(e){let t=new Set,n=[],r=Cu(e);for(let i=0;i<Su(e);i+=1){let a=e.faceStarts[i],o=e.faceStarts[i+1];for(let i=a;i<o;i+=1){let s=e.faceVertices[i],c=e.faceVertices[i+1===o?a:i+1],l=Math.min(s,c),u=Math.max(s,c),d=l*r+u;t.has(d)||(t.add(d),n.push(l,u))}}return new Uint32Array(n)}function Du(e){let t=Su(e),n=new Float32Array(t*3);for(let r=0;r<t;r+=1)n.set(wu(e,r),r*3);let r=Cu(e),i=new Uint32Array(r+1);for(let t of e.faceVertices)i[t+1]+=1;for(let e=0;e<r;e+=1)i[e+1]+=i[e];let a=new Uint32Array(e.faceVertices.length),o=i.slice(0,r);for(let n=0;n<t;n+=1)for(let t=e.faceStarts[n];t<e.faceStarts[n+1];t+=1)a[o[e.faceVertices[t]]++]=n;let s=new Float32Array(e.faceVertices.length*3);for(let r=0;r<t;r+=1){let t=e.smoothing[r];for(let o=e.faceStarts[r];o<e.faceStarts[r+1];o+=1){let c=n[r*3],l=n[r*3+1],u=n[r*3+2];if(t!==0){c=0,l=0,u=0;let r=e.faceVertices[o];for(let o=i[r];o<i[r+1];o+=1){let r=a[o];(e.smoothing[r]&t)!==0&&(c+=n[r*3],l+=n[r*3+1],u+=n[r*3+2])}}let d=Math.hypot(c,l,u)||1;s[o*3]=c/d,s[o*3+1]=l/d,s[o*3+2]=u/d}}return s}function Ou(e){let t=[1/0,1/0,1/0],n=[-1/0,-1/0,-1/0];for(let r=0;r<e.positions.length;r+=3)for(let i=0;i<3;i+=1){let a=e.positions[r+i];a<t[i]&&(t[i]=a),a>n[i]&&(n[i]=a)}return Cu(e)?{min:t,max:n}:{min:[0,0,0],max:[0,0,0]}}function ku(e){let t=e.positions.slice();for(let e=2;e<t.length;e+=3)t[e]=-t[e]||0;let n=e.faceVertices.slice();for(let t=0;t<Su(e);t+=1)n.subarray(e.faceStarts[t],e.faceStarts[t+1]).reverse();return{...e,positions:t,faceVertices:n}}function Au(e){let t=e>>>0;return()=>{t=t+1831565813>>>0;let e=t;return e=Math.imul(e^e>>>15,e|1),e^=e+Math.imul(e^e>>>7,e|61),((e^e>>>14)>>>0)/4294967296}}var ju=e=>e*e*e*(e*(e*6-15)+10),Mu=(e,t,n)=>t+e*(n-t);function Nu(e,t,n,r){let i=e&15,a=i<8?t:n,o=i<4?n:i===12||i===14?t:r;return(i&1?-a:a)+(i&2?-o:o)}function Pu(e){let t=Array.from({length:256},(e,t)=>t),n=Au(e);for(let e=255;e>0;--e){let r=Math.floor(n()*(e+1));[t[e],t[r]]=[t[r],t[e]]}let r=new Uint8Array(512);for(let e=0;e<512;e+=1)r[e]=t[e&255];return(e,t,n)=>{let i=Math.floor(e),a=Math.floor(t),o=Math.floor(n),s=i&255,c=a&255,l=o&255;e-=i,t-=a,n-=o;let u=ju(e),d=ju(t),f=ju(n),p=r[s]+c,m=r[p]+l,h=r[p+1]+l,g=r[s+1]+c,_=r[g]+l,v=r[g+1]+l;return Mu(f,Mu(d,Mu(u,Nu(r[m],e,t,n),Nu(r[_],e-1,t,n)),Mu(u,Nu(r[h],e,t-1,n),Nu(r[v],e-1,t-1,n))),Mu(d,Mu(u,Nu(r[m+1],e,t,n-1),Nu(r[_+1],e-1,t,n-1)),Mu(u,Nu(r[h+1],e,t-1,n-1),Nu(r[v+1],e-1,t-1,n-1))))}}function Fu(e,t,n){let r=Pu(e),i=Array.from({length:t},(e,t)=>t===0?1:Math.max(0,n)**t),a=i.reduce((e,t)=>e+t,0);return(e,n,o)=>{let s=0;for(let a=0;a<t;a+=1){let t=2**a;s+=i[a]*r(e*t,n*t,o*t)}return s/a}}var Iu=Math.PI/180,Lu={x:[0,1,2],y:[1,2,0],z:[2,0,1]};function Ru(e,t){let[n,r,i]=Lu[bu(t,`axis`)]??Lu.z,a=yu(t,`limit`),o=Ou(e),s=a?Math.min(0,J(t,`lower`)):o.min[n],c=a?Math.max(0,J(t,`upper`)):o.max[n];return c-s>0?{along:n,u:r,v:i,low:s,high:c,length:c-s,limited:a}:void 0}var zu=(e,t)=>e.limited?Math.min(e.high,Math.max(e.low,t)):t;function Bu(e,t,n){let r=e.positions,i=new Float32Array(r.length);for(let e=0;e<r.length;e+=3){let[a,o,s]=n(r[e+t.along],r[e+t.u],r[e+t.v]);i[e+t.along]=a,i[e+t.u]=o,i[e+t.v]=s}return{...e,positions:i}}function Vu(e,t){let n=J(t,`angle`)*Iu,r=Ru(e,t);if(!r||Math.abs(n)<1e-9)return e;let i=n/r.length,a=1/i,o=J(t,`direction`)*Iu,s=Math.cos(o),c=Math.sin(o);return Bu(e,r,(e,t,n)=>{let o=t*s+n*c,l=n*s-t*c,u=zu(r,e),d=e-u,f=i*u,p=Math.cos(f),m=Math.sin(f),h=a-(a-o)*p+d*m;return[(a-o)*m+d*p,h*s-l*c,h*c+l*s]})}function Hu(e,t){let n=J(t,`amount`),r=J(t,`curve`),i=Ru(e,t);if(!i||n===0&&r===0)return e;let a=yu(t,`symmetry`);return Bu(e,i,(e,t,o)=>{let s=zu(i,e),c=a?Math.abs(s/i.length):s/i.length,l=(s-i.low)/i.length,u=1+n*c+2*r*l*(1-l);return[e,t*u,o*u]})}function Uu(e,t){let n=J(t,`angle`)*Iu,r=Ru(e,t);if(!r||Math.abs(n)<1e-9)return e;let i=2**(J(t,`bias`)/50);return Bu(e,r,(e,t,a)=>{let o=zu(r,e)/r.length,s=n*Math.sign(o)*Math.abs(o)**i,c=Math.cos(s),l=Math.sin(s);return[e,t*c-a*l,t*l+a*c]})}function Wu(e,t){let n=J(t,`amount`),r=Ru(e,t);if(!r||n===0)return e;let i=J(t,`direction`)*Iu,a=Math.cos(i)*n,o=Math.sin(i)*n;return Bu(e,r,(e,t,n)=>{let i=zu(r,e)/r.length;return[e,t+a*i,n+o*i]})}function Gu(e,t){let n=1+J(t,`stretch`),r=J(t,`amplify`),i=Ru(e,t);if(!i||n===1&&r===0)return e;let a=(1/Math.sqrt(Math.max(.001,Math.abs(n)))-1)*(1+r),o=(i.low+i.high)/2,s=i.length/2;return Bu(e,i,(e,t,r)=>{let c=(zu(i,e)-o)/s,l=1+a*(1-c*c);return[e*n,t*l,r*l]})}function Ku(e,t){let n=Math.min(1,Math.max(0,J(t,`percent`)/100)),r=e.positions.length/3;if(n===0||r===0)return e;let{min:i,max:a}=Ou(e),o=[0,1,2].map(e=>(i[e]+a[e])/2),s=e.positions,c=0;for(let e=0;e<s.length;e+=3)c+=Math.hypot(s[e]-o[0],s[e+1]-o[1],s[e+2]-o[2]);let l=c/r,u=new Float32Array(s.length);for(let e=0;e<s.length;e+=3){let t=s[e]-o[0],r=s[e+1]-o[1],i=s[e+2]-o[2],a=Math.hypot(t,r,i),c=a>0?(a+(l-a)*n)/a:1;u[e]=o[0]+t*c,u[e+1]=o[1]+r*c,u[e+2]=o[2]+i*c}return{...e,positions:u}}function qu(e,t){let n=[J(t,`strength_x`),J(t,`strength_y`),J(t,`strength_z`)];if(n.every(e=>e===0))return e;let r=Math.max(1e-6,J(t,`scale`)),i=yu(t,`fractal`)?Math.max(1,Math.round(J(t,`iterations`))):1,a=Fu(Math.round(J(t,`seed`)),i,J(t,`roughness`)),o=e.positions,s=new Float32Array(o.length);for(let e=0;e<o.length;e+=3){let t=o[e]/r,i=o[e+1]/r,c=o[e+2]/r;for(let r=0;r<3;r+=1)s[e+r]=o[e+r]+(n[r]?n[r]*a(t+31.37*r+.37,i+17.71*r+.71,c+47.13*r+.13):0)}return{...e,positions:s}}var Ju=1e6;function Yu(e,t,n,r=Ju){let i=e,a=0;for(;a<t&&i.faceVertices.length>0&&i.faceVertices.length<=r;)i=Xu(i,n),a+=1;return{mesh:i,applied:a}}function Xu(e,t){let n=Cu(e),r=Su(e),{positions:i,faceStarts:a,faceVertices:o}=e,s=(e,t)=>e+1===a[t+1]?a[t]:e+1,c=new Map,l=[],u=[],d=new Uint32Array(o.length);for(let e=0;e<r;e+=1)for(let t=a[e];t<a[e+1];t+=1){let r=o[t],i=o[s(t,e)],a=Math.min(r,i)*n+Math.max(r,i),f=c.get(a);f===void 0?(f=l.length/2,c.set(a,f),l.push(r,i),u.push(e,-1,0)):u[f*3+1]===-1&&(u[f*3+1]=e),u[f*3+2]+=1,d[t]=f}let f=l.length/2,p=new Float64Array(r*3);for(let e=0;e<r;e+=1){let t=a[e+1]-a[e];for(let n=a[e];n<a[e+1];n+=1)for(let r=0;r<3;r+=1)p[e*3+r]+=i[o[n]*3+r]/t}let m=e=>u[e*3+2]!==2,h=new Float64Array(f*3);for(let e=0;e<f;e+=1){let t=l[e*2],n=l[e*2+1];for(let r=0;r<3;r+=1){let a=(i[t*3+r]+i[n*3+r])/2;h[e*3+r]=m(e)?a:(a+(p[u[e*3]*3+r]+p[u[e*3+1]*3+r])/2)/2}}let g=new Float64Array(n*3),_=new Uint32Array(n),v=new Float64Array(n*3),y=new Uint32Array(n),b=new Float64Array(n*3),x=new Uint32Array(n);for(let e=0;e<r;e+=1)for(let t=a[e];t<a[e+1];t+=1){let n=o[t];_[n]+=1;for(let t=0;t<3;t+=1)g[n*3+t]+=p[e*3+t]}for(let e=0;e<f;e+=1){let t=l[e*2],n=l[e*2+1];for(let[r,a]of[[t,n],[n,t]]){y[r]+=1;for(let e=0;e<3;e+=1)v[r*3+e]+=(i[r*3+e]+i[a*3+e])/2;if(m(e)){x[r]+=1;for(let e=0;e<3;e+=1)b[r*3+e]+=i[a*3+e]}}}let S=new Float32Array((n+f+r)*3);for(let e=0;e<n;e+=1){let t=y[e];for(let n=0;n<3;n+=1){let r=i[e*3+n],a=r;x[e]===2&&_[e]>1?a=.75*r+.125*b[e*3+n]:x[e]===0&&t>=3&&_[e]>0&&(a=(g[e*3+n]/_[e]+2*v[e*3+n]/t+(t-3)*r)/t),S[e*3+n]=a}}S.set(h,n*3),S.set(p,(n+f)*3);let C=new Uint32Array(o.length+1),w=new Uint32Array(o.length*4),T=new Uint32Array(o.length),E=0;for(let i=0;i<r;i+=1){let r=a[i],s=a[i+1];for(let a=r;a<s;a+=1){let c=a===r?s-1:a-1;w.set([o[a],n+d[a],n+f+i,n+d[c]],E*4),T[E]=t?1:e.smoothing[i],E+=1,C[E]=E*4}}return{positions:S,faceStarts:C,faceVertices:w,smoothing:T}}var Zu=[`bend`,`taper`,`twist`,`noise`,`skew`,`stretch`,`spherify`,`meshsmooth`],Qu=e=>hu(`axis`,e,[[`x`,`X`],[`y`,`Y`],[`z`,`Z`]],`z`),$u=[fu(`limit`,`Limit Effect`,!1),uu(`upper`,`Upper Limit`,0),uu(`lower`,`Lower Limit`,0,!0)],ed=e=>(t,n)=>({mesh:e(t,n)}),td={bend:{label:`Bend`,apply:ed(Vu),params:[pu(`angle`,`Angle`,0),pu(`direction`,`Direction`,0),Qu(`Bend Axis`),...$u]},taper:{label:`Taper`,apply:ed(Hu),params:[mu(`amount`,`Amount`,0,-10,10),mu(`curve`,`Curve`,0,-10,10),Qu(`Primary Axis`),fu(`symmetry`,`Symmetry`,!1),...$u]},twist:{label:`Twist`,apply:ed(Uu),params:[pu(`angle`,`Angle`,0),mu(`bias`,`Bias`,0,-100,100),Qu(`Twist Axis`),...$u]},noise:{label:`Noise`,apply:ed(qu),params:[du(`seed`,`Seed`,0,0,99999),uu(`scale`,`Scale`,100),fu(`fractal`,`Fractal`,!1),mu(`roughness`,`Roughness`,0,0,1),du(`iterations`,`Iterations`,6,1,10),uu(`strength_x`,`Strength X`,0,!0),uu(`strength_y`,`Strength Y`,0,!0),uu(`strength_z`,`Strength Z`,0,!0)]},skew:{label:`Skew`,apply:ed(Wu),params:[uu(`amount`,`Amount`,0,!0),pu(`direction`,`Direction`,0),Qu(`Skew Axis`),...$u]},stretch:{label:`Stretch`,apply:ed(Gu),params:[mu(`stretch`,`Stretch`,0,-10,10),mu(`amplify`,`Amplify`,0,-10,10),Qu(`Stretch Axis`),...$u]},spherify:{label:`Spherify`,apply:ed(Ku),params:[mu(`percent`,`Percent`,100,0,100)]},meshsmooth:{label:`MeshSmooth`,params:[du(`iterations`,`Iterations`,1,0,4),fu(`smooth`,`Smooth Result`,!0)],apply:(e,t)=>{let n=J(t,`iterations`),r=Yu(e,n,yu(t,`smooth`));return r.applied<n?{mesh:r.mesh,note:`Smoothed ${r.applied} of ${n} times; more would pass ${Ju.toLocaleString(`en-US`)} faces.`}:{mesh:r.mesh}}}};function nd(e){return typeof e==`string`&&Zu.includes(e)}function rd(e){let t=Math.abs(J(e,`width`)),n=Math.abs(J(e,`length`)),r=J(e,`height`),i=J(e,`width_segments`),a=J(e,`length_segments`),o=J(e,`height_segments`),s=new xu,c=new Map,l=(e,l,u)=>{let d=e+(i+1)*(l+(a+1)*u),f=c.get(d);return f===void 0&&(f=s.vertex(-t/2+t*e/i,-n/2+n*l/a,Math.abs(r)*u/o),c.set(d,f)),f};for(let e=0;e<i;e+=1){for(let t=0;t<a;t+=1)s.face([l(e,t,0),l(e,t+1,0),l(e+1,t+1,0),l(e+1,t,0)],1),s.face([l(e,t,o),l(e+1,t,o),l(e+1,t+1,o),l(e,t+1,o)],2);for(let t=0;t<o;t+=1)s.face([l(e,0,t),l(e+1,0,t),l(e+1,0,t+1),l(e,0,t+1)],4),s.face([l(e,a,t),l(e,a,t+1),l(e+1,a,t+1),l(e+1,a,t)],8)}for(let e=0;e<a;e+=1)for(let t=0;t<o;t+=1)s.face([l(0,e,t),l(0,e,t+1),l(0,e+1,t+1),l(0,e+1,t)],16),s.face([l(i,e,t),l(i,e+1,t),l(i,e+1,t+1),l(i,e,t+1)],32);let u=s.build();return r<0?ku(u):u}function id(e){let t=Math.abs(J(e,`width`)),n=Math.abs(J(e,`length`)),r=J(e,`width_segments`),i=J(e,`length_segments`),a=new xu,o=e=>Array.from({length:r+1},(o,s)=>a.vertex(-t/2+t*s/r,-n/2+n*e/i,0)),s=Array.from({length:i+1},(e,t)=>o(t));for(let e=0;e<i;e+=1)for(let t=0;t<r;t+=1)a.face([s[e][t],s[e][t+1],s[e+1][t+1],s[e+1][t]],1);return a.build()}function ad(e){let t=Math.abs(J(e,`width`)),n=Math.abs(J(e,`depth`)),r=J(e,`height`),i=new xu,a=[[-t/2,-n/2],[t/2,-n/2],[t/2,n/2],[-t/2,n/2]].map(([e,t])=>i.vertex(e,t,0)),o=i.vertex(0,0,Math.abs(r)),[s,c,l,u]=a;i.face([s,u,l,c],1),i.face([s,c,o],2),i.face([c,l,o],4),i.face([l,u,o],8),i.face([u,s,o],16);let d=i.build();return r<0?ku(d):d}var od=Math.PI*2;function sd(e){let t=Math.abs(J(e,`radius`)),n=J(e,`segments`),r=+!!yu(e,`smooth`),i=Math.max(2,Math.floor(n/2)),a=new xu,o=a.vertex(0,0,t),s=[];for(let e=1;e<i;e+=1){let r=Math.PI*e/i;s.push(Array.from({length:n},(e,i)=>{let o=od*i/n;return a.vertex(t*Math.sin(r)*Math.cos(o),t*Math.sin(r)*Math.sin(o),t*Math.cos(r))}))}let c=a.vertex(0,0,-t);for(let e=0;e<n;e+=1){let t=(e+1)%n;a.face([o,s[0][e],s[0][t]],r);for(let n=0;n+1<s.length;n+=1)a.face([s[n][e],s[n+1][e],s[n+1][t],s[n][t]],r);a.face([s[s.length-1][e],c,s[s.length-1][t]],r)}return a.build()}function cd(e){let t=Math.abs(J(e,`radius`)),n=J(e,`segments`),r=+!!yu(e,`smooth`),i=(1+Math.sqrt(5))/2,a=Math.atan(1/i),o=[[-1,i,0],[1,i,0],[-1,-i,0],[1,-i,0],[0,-1,i],[0,1,i],[0,-1,-i],[0,1,-i],[i,0,-1],[i,0,1],[-i,0,-1],[-i,0,1]].map(([e,t,n])=>[e,t*Math.cos(a)-n*Math.sin(a),t*Math.sin(a)+n*Math.cos(a)]),s=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]],c=new xu,l=new Map,u=(e,r,i,a,o)=>{let s=e[0]+(r[0]-e[0])*a/n+(i[0]-e[0])*o/n,u=e[1]+(r[1]-e[1])*a/n+(i[1]-e[1])*o/n,d=e[2]+(r[2]-e[2])*a/n+(i[2]-e[2])*o/n,f=Math.hypot(s,u,d),p=`${Math.round(s/f*1e7)},${Math.round(u/f*1e7)},${Math.round(d/f*1e7)}`,m=l.get(p);return m===void 0&&(m=c.vertex(t*s/f,t*u/f,t*d/f),l.set(p,m)),m};for(let[e,t,i]of s){let a=o[e],s=o[t],l=o[i];for(let e=0;e<n;e+=1)for(let t=0;t<n-e;t+=1)c.face([u(a,s,l,e,t),u(a,s,l,e+1,t),u(a,s,l,e,t+1)],r),e+t<n-1&&c.face([u(a,s,l,e+1,t),u(a,s,l,e+1,t+1),u(a,s,l,e,t+1)],r)}return c.build()}function ld(e,t,n,r){if(t===0){let t=e.vertex(0,0,n);return Array.from({length:r},()=>t)}return Array.from({length:r},(i,a)=>e.vertex(t*Math.cos(od*a/r),t*Math.sin(od*a/r),n))}function ud(e,t,n,r,i,a,o){if(n===0)return;let s=t.length;if(i<=1){e.face(a?t:[...t].reverse(),o);return}let c=t;for(let t=i-1;t>=0;--t){let l=t===0?ld(e,0,r,s):ld(e,n*t/i,r,s);for(let t=0;t<s;t+=1){let n=(t+1)%s;e.face(a?[c[t],c[n],l[n],l[t]]:[c[t],l[t],l[n],c[n]],o)}c=l}}function dd(e){let t=new xu,n=Math.abs(e.height),r=Array.from({length:e.heightSegments+1},(r,i)=>ld(t,e.bottom+(e.top-e.bottom)*i/e.heightSegments,n*i/e.heightSegments,e.sides));for(let n=0;n<e.heightSegments;n+=1)for(let i=0;i<e.sides;i+=1){let a=(i+1)%e.sides;t.face([r[n][i],r[n][a],r[n+1][a],r[n+1][i]],+!!e.smooth)}ud(t,r[e.heightSegments],e.top,n,e.capSegments,!0,2),ud(t,r[0],e.bottom,0,e.capSegments,!1,4);let i=t.build();return e.height<0?ku(i):i}var fd=e=>({height:J(e,`height`),heightSegments:J(e,`height_segments`),capSegments:J(e,`cap_segments`),sides:J(e,`sides`),smooth:yu(e,`smooth`)});function pd(e){let t=Math.abs(J(e,`radius`));return dd({...fd(e),bottom:t,top:t})}function md(e){return dd({...fd(e),bottom:Math.abs(J(e,`radius1`)),top:Math.abs(J(e,`radius2`))})}function hd(e){let{height:t,heightSegments:n,capSegments:r,sides:i,smooth:a}=fd(e),o=Math.abs(J(e,`radius1`)),s=Math.abs(J(e,`radius2`)),c=Math.max(o,s),l=Math.min(o,s),u=Math.abs(t),d=new xu,f=e=>u*e/n,p=Array.from({length:n+1},(e,t)=>ld(d,c,f(t),i)),m=Array.from({length:n+1},(e,t)=>ld(d,l,f(t),i));for(let e=0;e<n;e+=1)for(let t=0;t<i;t+=1){let n=(t+1)%i;d.face([p[e][t],p[e][n],p[e+1][n],p[e+1][t]],+!!a),d.face([m[e][t],m[e+1][t],m[e+1][n],m[e][n]],a?2:0)}for(let[e,t,a]of[[n,!0,4],[0,!1,8]]){let n=p[e];for(let o=r-1;o>=0;--o){let s=o===0?m[e]:ld(d,l+(c-l)*o/r,f(e),i);for(let e=0;e<i;e+=1){let r=(e+1)%i;d.face(t?[n[e],n[r],s[r],s[e]]:[n[e],s[e],s[r],n[r]],a)}n=s}}let h=d.build();return t<0?ku(h):h}function gd(e){let t=Math.abs(J(e,`radius1`)),n=Math.abs(J(e,`radius2`)),r=J(e,`segments`),i=J(e,`sides`),a=+!!yu(e,`smooth`),o=new xu,s=Array.from({length:r},(e,a)=>Array.from({length:i},(e,s)=>{let c=od*a/r,l=od*s/i;return o.vertex((t+n*Math.cos(l))*Math.cos(c),(t+n*Math.cos(l))*Math.sin(c),n*Math.sin(l))}));for(let e=0;e<r;e+=1)for(let t=0;t<i;t+=1){let n=(e+1)%r,c=(t+1)%i;o.face([s[e][t],s[n][t],s[n][c],s[e][c]],a)}return o.build()}var _d=1e3,vd=1001,yd=1002,bd=1003,xd=1004,Sd=1005,Cd=1006,wd=1007,Td=1008,Ed=1009,Dd=1010,Od=1011,kd=1012,Ad=1013,jd=1014,Md=1015,Nd=1016,Pd=1017,Fd=1018,Id=1020,Ld=35902,Rd=35899,zd=1021,Bd=1022,Vd=1023,Hd=1026,Ud=1027,Wd=1028,Gd=1029,Kd=1030,qd=1031,Jd=1033,Yd=33776,Xd=33777,Zd=33778,Qd=33779,$d=35840,ef=35841,tf=35842,nf=35843,rf=36196,af=37492,of=37496,sf=37488,cf=37489,lf=37490,uf=37491,df=37808,ff=37809,pf=37810,mf=37811,hf=37812,gf=37813,_f=37814,vf=37815,yf=37816,bf=37817,xf=37818,Sf=37819,Cf=37820,wf=37821,Tf=36492,Ef=36494,Df=36495,Of=36283,kf=36284,Af=36285,jf=36286,Mf=2300,Nf=2301,Pf=2302,Ff=2303,If=2400,Lf=2401,Rf=2402,zf=3200,Bf=`srgb`,Vf=`srgb-linear`,Hf=`linear`,Uf=`srgb`,Wf=7680,Gf=35044,Kf=2e3;function qf(e){for(let t=e.length-1;t>=0;--t)if(e[t]>=65535)return!0;return!1}function Jf(e){return ArrayBuffer.isView(e)&&!(e instanceof DataView)}function Yf(e){return document.createElementNS(`http://www.w3.org/1999/xhtml`,e)}function Xf(){let e=Yf(`canvas`);return e.style.display=`block`,e}var Zf={},Qf=null;function $f(...e){let t=`THREE.`+e.shift();Qf?Qf(`log`,t,...e):console.log(t,...e)}function ep(e){let t=e[0];if(typeof t==`string`&&t.startsWith(`TSL:`)){let t=e[1];t&&t.isStackTrace?e[0]+=` `+t.getLocation():e[1]=`Stack trace not available. Enable "THREE.Node.captureStackTrace" to capture stack traces.`}return e}function Y(...e){e=ep(e);let t=`THREE.`+e.shift();if(Qf)Qf(`warn`,t,...e);else{let n=e[0];n&&n.isStackTrace?console.warn(n.getError(t)):console.warn(t,...e)}}function X(...e){e=ep(e);let t=`THREE.`+e.shift();if(Qf)Qf(`error`,t,...e);else{let n=e[0];n&&n.isStackTrace?console.error(n.getError(t)):console.error(t,...e)}}function tp(...e){let t=e.join(` `);t in Zf||(Zf[t]=!0,Y(...e))}function np(e,t,n){return new Promise(function(r,i){function a(){switch(e.clientWaitSync(t,e.SYNC_FLUSH_COMMANDS_BIT,0)){case e.WAIT_FAILED:i();break;case e.TIMEOUT_EXPIRED:setTimeout(a,n);break;default:r()}}setTimeout(a,n)})}var rp={0:1,2:6,4:7,3:5,1:0,6:2,7:4,5:3},ip=class{addEventListener(e,t){this._listeners===void 0&&(this._listeners={});let n=this._listeners;n[e]===void 0&&(n[e]=[]),n[e].indexOf(t)===-1&&n[e].push(t)}hasEventListener(e,t){let n=this._listeners;return n===void 0?!1:n[e]!==void 0&&n[e].indexOf(t)!==-1}removeEventListener(e,t){let n=this._listeners;if(n===void 0)return;let r=n[e];if(r!==void 0){let e=r.indexOf(t);e!==-1&&r.splice(e,1)}}dispatchEvent(e){let t=this._listeners;if(t===void 0)return;let n=t[e.type];if(n!==void 0){e.target=this;let t=n.slice(0);for(let n=0,r=t.length;n<r;n++)t[n].call(this,e);e.target=null}}},ap=`00.01.02.03.04.05.06.07.08.09.0a.0b.0c.0d.0e.0f.10.11.12.13.14.15.16.17.18.19.1a.1b.1c.1d.1e.1f.20.21.22.23.24.25.26.27.28.29.2a.2b.2c.2d.2e.2f.30.31.32.33.34.35.36.37.38.39.3a.3b.3c.3d.3e.3f.40.41.42.43.44.45.46.47.48.49.4a.4b.4c.4d.4e.4f.50.51.52.53.54.55.56.57.58.59.5a.5b.5c.5d.5e.5f.60.61.62.63.64.65.66.67.68.69.6a.6b.6c.6d.6e.6f.70.71.72.73.74.75.76.77.78.79.7a.7b.7c.7d.7e.7f.80.81.82.83.84.85.86.87.88.89.8a.8b.8c.8d.8e.8f.90.91.92.93.94.95.96.97.98.99.9a.9b.9c.9d.9e.9f.a0.a1.a2.a3.a4.a5.a6.a7.a8.a9.aa.ab.ac.ad.ae.af.b0.b1.b2.b3.b4.b5.b6.b7.b8.b9.ba.bb.bc.bd.be.bf.c0.c1.c2.c3.c4.c5.c6.c7.c8.c9.ca.cb.cc.cd.ce.cf.d0.d1.d2.d3.d4.d5.d6.d7.d8.d9.da.db.dc.dd.de.df.e0.e1.e2.e3.e4.e5.e6.e7.e8.e9.ea.eb.ec.ed.ee.ef.f0.f1.f2.f3.f4.f5.f6.f7.f8.f9.fa.fb.fc.fd.fe.ff`.split(`.`),op=Math.PI/180,sp=180/Math.PI;function cp(){let e=Math.random()*4294967295|0,t=Math.random()*4294967295|0,n=Math.random()*4294967295|0,r=Math.random()*4294967295|0;return(ap[e&255]+ap[e>>8&255]+ap[e>>16&255]+ap[e>>24&255]+`-`+ap[t&255]+ap[t>>8&255]+`-`+ap[t>>16&15|64]+ap[t>>24&255]+`-`+ap[n&63|128]+ap[n>>8&255]+`-`+ap[n>>16&255]+ap[n>>24&255]+ap[r&255]+ap[r>>8&255]+ap[r>>16&255]+ap[r>>24&255]).toLowerCase()}function lp(e,t,n){return Math.max(t,Math.min(n,e))}function up(e,t){return(e%t+t)%t}function dp(e,t,n){return(1-n)*e+n*t}function fp(e,t){switch(t.constructor){case Float32Array:return e;case Uint32Array:return e/4294967295;case Uint16Array:return e/65535;case Uint8Array:return e/255;case Int32Array:return Math.max(e/2147483647,-1);case Int16Array:return Math.max(e/32767,-1);case Int8Array:return Math.max(e/127,-1);default:throw Error(`THREE.MathUtils: Invalid component type.`)}}function pp(e,t){switch(t.constructor){case Float32Array:return e;case Uint32Array:return Math.round(e*4294967295);case Uint16Array:return Math.round(e*65535);case Uint8Array:return Math.round(e*255);case Int32Array:return Math.round(e*2147483647);case Int16Array:return Math.round(e*32767);case Int8Array:return Math.round(e*127);default:throw Error(`THREE.MathUtils: Invalid component type.`)}}var mp=class e{static{e.prototype.isVector2=!0}constructor(e=0,t=0){this.x=e,this.y=t}get width(){return this.x}set width(e){this.x=e}get height(){return this.y}set height(e){this.y=e}set(e,t){return this.x=e,this.y=t,this}setScalar(e){return this.x=e,this.y=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;default:throw Error(`THREE.Vector2: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;default:throw Error(`THREE.Vector2: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y)}copy(e){return this.x=e.x,this.y=e.y,this}add(e){return this.x+=e.x,this.y+=e.y,this}addScalar(e){return this.x+=e,this.y+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this}subScalar(e){return this.x-=e,this.y-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this}multiply(e){return this.x*=e.x,this.y*=e.y,this}multiplyScalar(e){return this.x*=e,this.y*=e,this}divide(e){return this.x/=e.x,this.y/=e.y,this}divideScalar(e){return this.multiplyScalar(1/e)}applyMatrix3(e){let t=this.x,n=this.y,r=e.elements;return this.x=r[0]*t+r[3]*n+r[6],this.y=r[1]*t+r[4]*n+r[7],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this}clamp(e,t){return this.x=lp(this.x,e.x,t.x),this.y=lp(this.y,e.y,t.y),this}clampScalar(e,t){return this.x=lp(this.x,e,t),this.y=lp(this.y,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(lp(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(e){return this.x*e.x+this.y*e.y}cross(e){return this.x*e.y-this.y*e.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(e){let t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;let n=this.dot(e)/t;return Math.acos(lp(n,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){let t=this.x-e.x,n=this.y-e.y;return t*t+n*n}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this}equals(e){return e.x===this.x&&e.y===this.y}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this}rotateAround(e,t){let n=Math.cos(t),r=Math.sin(t),i=this.x-e.x,a=this.y-e.y;return this.x=i*n-a*r+e.x,this.y=i*r+a*n+e.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}},hp=class{constructor(e=0,t=0,n=0,r=1){this.isQuaternion=!0,this._x=e,this._y=t,this._z=n,this._w=r}static slerpFlat(e,t,n,r,i,a,o){let s=n[r+0],c=n[r+1],l=n[r+2],u=n[r+3],d=i[a+0],f=i[a+1],p=i[a+2],m=i[a+3];if(u!==m||s!==d||c!==f||l!==p){let e=s*d+c*f+l*p+u*m;e<0&&(d=-d,f=-f,p=-p,m=-m,e=-e);let t=1-o;if(e<.9995){let n=Math.acos(e),r=Math.sin(n);t=Math.sin(t*n)/r,o=Math.sin(o*n)/r,s=s*t+d*o,c=c*t+f*o,l=l*t+p*o,u=u*t+m*o}else{s=s*t+d*o,c=c*t+f*o,l=l*t+p*o,u=u*t+m*o;let e=1/Math.sqrt(s*s+c*c+l*l+u*u);s*=e,c*=e,l*=e,u*=e}}e[t]=s,e[t+1]=c,e[t+2]=l,e[t+3]=u}static multiplyQuaternionsFlat(e,t,n,r,i,a){let o=n[r],s=n[r+1],c=n[r+2],l=n[r+3],u=i[a],d=i[a+1],f=i[a+2],p=i[a+3];return e[t]=o*p+l*u+s*f-c*d,e[t+1]=s*p+l*d+c*u-o*f,e[t+2]=c*p+l*f+o*d-s*u,e[t+3]=l*p-o*u-s*d-c*f,e}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get w(){return this._w}set w(e){this._w=e,this._onChangeCallback()}set(e,t,n,r){return this._x=e,this._y=t,this._z=n,this._w=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(e){return this._x=e.x,this._y=e.y,this._z=e.z,this._w=e.w,this._onChangeCallback(),this}setFromEuler(e,t=!0){let n=e._x,r=e._y,i=e._z,a=e._order,o=Math.cos,s=Math.sin,c=o(n/2),l=o(r/2),u=o(i/2),d=s(n/2),f=s(r/2),p=s(i/2);switch(a){case`XYZ`:this._x=d*l*u+c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u-d*f*p;break;case`YXZ`:this._x=d*l*u+c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u+d*f*p;break;case`ZXY`:this._x=d*l*u-c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u-d*f*p;break;case`ZYX`:this._x=d*l*u-c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u+d*f*p;break;case`YZX`:this._x=d*l*u+c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u-d*f*p;break;case`XZY`:this._x=d*l*u-c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u+d*f*p;break;default:Y(`Quaternion: .setFromEuler() encountered an unknown order: `+a)}return t===!0&&this._onChangeCallback(),this}setFromAxisAngle(e,t){let n=t/2,r=Math.sin(n);return this._x=e.x*r,this._y=e.y*r,this._z=e.z*r,this._w=Math.cos(n),this._onChangeCallback(),this}setFromRotationMatrix(e){let t=e.elements,n=t[0],r=t[4],i=t[8],a=t[1],o=t[5],s=t[9],c=t[2],l=t[6],u=t[10],d=n+o+u;if(d>0){let e=.5/Math.sqrt(d+1);this._w=.25/e,this._x=(l-s)*e,this._y=(i-c)*e,this._z=(a-r)*e}else if(n>o&&n>u){let e=2*Math.sqrt(1+n-o-u);this._w=(l-s)/e,this._x=.25*e,this._y=(r+a)/e,this._z=(i+c)/e}else if(o>u){let e=2*Math.sqrt(1+o-n-u);this._w=(i-c)/e,this._x=(r+a)/e,this._y=.25*e,this._z=(s+l)/e}else{let e=2*Math.sqrt(1+u-n-o);this._w=(a-r)/e,this._x=(i+c)/e,this._y=(s+l)/e,this._z=.25*e}return this._onChangeCallback(),this}setFromUnitVectors(e,t){let n=e.dot(t)+1;return n<1e-8?(n=0,Math.abs(e.x)>Math.abs(e.z)?(this._x=-e.y,this._y=e.x,this._z=0,this._w=n):(this._x=0,this._y=-e.z,this._z=e.y,this._w=n)):(this._x=e.y*t.z-e.z*t.y,this._y=e.z*t.x-e.x*t.z,this._z=e.x*t.y-e.y*t.x,this._w=n),this.normalize()}angleTo(e){return 2*Math.acos(Math.abs(lp(this.dot(e),-1,1)))}rotateTowards(e,t){let n=this.angleTo(e);if(n===0)return this;let r=Math.min(1,t/n);return this.slerp(e,r),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(e){return this._x*e._x+this._y*e._y+this._z*e._z+this._w*e._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let e=this.length();return e===0?(this._x=0,this._y=0,this._z=0,this._w=1):(e=1/e,this._x*=e,this._y*=e,this._z*=e,this._w*=e),this._onChangeCallback(),this}multiply(e){return this.multiplyQuaternions(this,e)}premultiply(e){return this.multiplyQuaternions(e,this)}multiplyQuaternions(e,t){let n=e._x,r=e._y,i=e._z,a=e._w,o=t._x,s=t._y,c=t._z,l=t._w;return this._x=n*l+a*o+r*c-i*s,this._y=r*l+a*s+i*o-n*c,this._z=i*l+a*c+n*s-r*o,this._w=a*l-n*o-r*s-i*c,this._onChangeCallback(),this}slerp(e,t){let n=e._x,r=e._y,i=e._z,a=e._w,o=this.dot(e);o<0&&(n=-n,r=-r,i=-i,a=-a,o=-o);let s=1-t;if(o<.9995){let e=Math.acos(o),c=Math.sin(e);s=Math.sin(s*e)/c,t=Math.sin(t*e)/c,this._x=this._x*s+n*t,this._y=this._y*s+r*t,this._z=this._z*s+i*t,this._w=this._w*s+a*t,this._onChangeCallback()}else this._x=this._x*s+n*t,this._y=this._y*s+r*t,this._z=this._z*s+i*t,this._w=this._w*s+a*t,this.normalize();return this}slerpQuaternions(e,t,n){return this.copy(e).slerp(t,n)}random(){let e=2*Math.PI*Math.random(),t=2*Math.PI*Math.random(),n=Math.random(),r=Math.sqrt(1-n),i=Math.sqrt(n);return this.set(r*Math.sin(e),r*Math.cos(e),i*Math.sin(t),i*Math.cos(t))}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._w===this._w}fromArray(e,t=0){return this._x=e[t],this._y=e[t+1],this._z=e[t+2],this._w=e[t+3],this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._w,e}fromBufferAttribute(e,t){return this._x=e.getX(t),this._y=e.getY(t),this._z=e.getZ(t),this._w=e.getW(t),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}},Z=class e{static{e.prototype.isVector3=!0}constructor(e=0,t=0,n=0){this.x=e,this.y=t,this.z=n}set(e,t,n){return n===void 0&&(n=this.z),this.x=e,this.y=t,this.z=n,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;default:throw Error(`THREE.Vector3: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw Error(`THREE.Vector3: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this}multiplyVectors(e,t){return this.x=e.x*t.x,this.y=e.y*t.y,this.z=e.z*t.z,this}applyEuler(e){return this.applyQuaternion(_p.setFromEuler(e))}applyAxisAngle(e,t){return this.applyQuaternion(_p.setFromAxisAngle(e,t))}applyMatrix3(e){let t=this.x,n=this.y,r=this.z,i=e.elements;return this.x=i[0]*t+i[3]*n+i[6]*r,this.y=i[1]*t+i[4]*n+i[7]*r,this.z=i[2]*t+i[5]*n+i[8]*r,this}applyNormalMatrix(e){return this.applyMatrix3(e).normalize()}applyMatrix4(e){let t=this.x,n=this.y,r=this.z,i=e.elements,a=1/(i[3]*t+i[7]*n+i[11]*r+i[15]);return this.x=(i[0]*t+i[4]*n+i[8]*r+i[12])*a,this.y=(i[1]*t+i[5]*n+i[9]*r+i[13])*a,this.z=(i[2]*t+i[6]*n+i[10]*r+i[14])*a,this}applyQuaternion(e){let t=this.x,n=this.y,r=this.z,i=e.x,a=e.y,o=e.z,s=e.w,c=2*(a*r-o*n),l=2*(o*t-i*r),u=2*(i*n-a*t);return this.x=t+s*c+a*u-o*l,this.y=n+s*l+o*c-i*u,this.z=r+s*u+i*l-a*c,this}project(e){return this.applyMatrix4(e.matrixWorldInverse).applyMatrix4(e.projectionMatrix)}unproject(e){return this.applyMatrix4(e.projectionMatrixInverse).applyMatrix4(e.matrixWorld)}transformDirection(e){let t=this.x,n=this.y,r=this.z,i=e.elements;return this.x=i[0]*t+i[4]*n+i[8]*r,this.y=i[1]*t+i[5]*n+i[9]*r,this.z=i[2]*t+i[6]*n+i[10]*r,this.normalize()}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this}divideScalar(e){return this.multiplyScalar(1/e)}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this}clamp(e,t){return this.x=lp(this.x,e.x,t.x),this.y=lp(this.y,e.y,t.y),this.z=lp(this.z,e.z,t.z),this}clampScalar(e,t){return this.x=lp(this.x,e,t),this.y=lp(this.y,e,t),this.z=lp(this.z,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(lp(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this.z=e.z+(t.z-e.z)*n,this}cross(e){return this.crossVectors(this,e)}crossVectors(e,t){let n=e.x,r=e.y,i=e.z,a=t.x,o=t.y,s=t.z;return this.x=r*s-i*o,this.y=i*a-n*s,this.z=n*o-r*a,this}projectOnVector(e){let t=e.lengthSq();if(t===0)return this.set(0,0,0);let n=e.dot(this)/t;return this.copy(e).multiplyScalar(n)}projectOnPlane(e){return gp.copy(this).projectOnVector(e),this.sub(gp)}reflect(e){return this.sub(gp.copy(e).multiplyScalar(2*this.dot(e)))}angleTo(e){let t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;let n=this.dot(e)/t;return Math.acos(lp(n,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){let t=this.x-e.x,n=this.y-e.y,r=this.z-e.z;return t*t+n*n+r*r}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)+Math.abs(this.z-e.z)}setFromSpherical(e){return this.setFromSphericalCoords(e.radius,e.phi,e.theta)}setFromSphericalCoords(e,t,n){let r=Math.sin(t)*e;return this.x=r*Math.sin(n),this.y=Math.cos(t)*e,this.z=r*Math.cos(n),this}setFromCylindrical(e){return this.setFromCylindricalCoords(e.radius,e.theta,e.y)}setFromCylindricalCoords(e,t,n){return this.x=e*Math.sin(t),this.y=n,this.z=e*Math.cos(t),this}setFromMatrixPosition(e){let t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this}setFromMatrixScale(e){let t=this.setFromMatrixColumn(e,0).length(),n=this.setFromMatrixColumn(e,1).length(),r=this.setFromMatrixColumn(e,2).length();return this.x=t,this.y=n,this.z=r,this}setFromMatrixColumn(e,t){return this.fromArray(e.elements,t*4)}setFromMatrix3Column(e,t){return this.fromArray(e.elements,t*3)}setFromEuler(e){return this.x=e._x,this.y=e._y,this.z=e._z,this}setFromColor(e){return this.x=e.r,this.y=e.g,this.z=e.b,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){let e=Math.random()*Math.PI*2,t=Math.random()*2-1,n=Math.sqrt(1-t*t);return this.x=n*Math.cos(e),this.y=t,this.z=n*Math.sin(e),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}},gp=new Z,_p=new hp,Q=class e{static{e.prototype.isMatrix3=!0}constructor(e,t,n,r,i,a,o,s,c){this.elements=[1,0,0,0,1,0,0,0,1],e!==void 0&&this.set(e,t,n,r,i,a,o,s,c)}set(e,t,n,r,i,a,o,s,c){let l=this.elements;return l[0]=e,l[1]=r,l[2]=o,l[3]=t,l[4]=i,l[5]=s,l[6]=n,l[7]=a,l[8]=c,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(e){let t=this.elements,n=e.elements;return t[0]=n[0],t[1]=n[1],t[2]=n[2],t[3]=n[3],t[4]=n[4],t[5]=n[5],t[6]=n[6],t[7]=n[7],t[8]=n[8],this}extractBasis(e,t,n){return e.setFromMatrix3Column(this,0),t.setFromMatrix3Column(this,1),n.setFromMatrix3Column(this,2),this}setFromMatrix4(e){let t=e.elements;return this.set(t[0],t[4],t[8],t[1],t[5],t[9],t[2],t[6],t[10]),this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){let n=e.elements,r=t.elements,i=this.elements,a=n[0],o=n[3],s=n[6],c=n[1],l=n[4],u=n[7],d=n[2],f=n[5],p=n[8],m=r[0],h=r[3],g=r[6],_=r[1],v=r[4],y=r[7],b=r[2],x=r[5],S=r[8];return i[0]=a*m+o*_+s*b,i[3]=a*h+o*v+s*x,i[6]=a*g+o*y+s*S,i[1]=c*m+l*_+u*b,i[4]=c*h+l*v+u*x,i[7]=c*g+l*y+u*S,i[2]=d*m+f*_+p*b,i[5]=d*h+f*v+p*x,i[8]=d*g+f*y+p*S,this}multiplyScalar(e){let t=this.elements;return t[0]*=e,t[3]*=e,t[6]*=e,t[1]*=e,t[4]*=e,t[7]*=e,t[2]*=e,t[5]*=e,t[8]*=e,this}determinant(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8];return t*a*l-t*o*c-n*i*l+n*o*s+r*i*c-r*a*s}invert(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8],u=l*a-o*c,d=o*s-l*i,f=c*i-a*s,p=t*u+n*d+r*f;if(p===0)return this.set(0,0,0,0,0,0,0,0,0);let m=1/p;return e[0]=u*m,e[1]=(r*c-l*n)*m,e[2]=(o*n-r*a)*m,e[3]=d*m,e[4]=(l*t-r*s)*m,e[5]=(r*i-o*t)*m,e[6]=f*m,e[7]=(n*s-c*t)*m,e[8]=(a*t-n*i)*m,this}transpose(){let e,t=this.elements;return e=t[1],t[1]=t[3],t[3]=e,e=t[2],t[2]=t[6],t[6]=e,e=t[5],t[5]=t[7],t[7]=e,this}getNormalMatrix(e){return this.setFromMatrix4(e).invert().transpose()}transposeIntoArray(e){let t=this.elements;return e[0]=t[0],e[1]=t[3],e[2]=t[6],e[3]=t[1],e[4]=t[4],e[5]=t[7],e[6]=t[2],e[7]=t[5],e[8]=t[8],this}setUvTransform(e,t,n,r,i,a,o){let s=Math.cos(i),c=Math.sin(i);return this.set(n*s,n*c,-n*(s*a+c*o)+a+e,-r*c,r*s,-r*(-c*a+s*o)+o+t,0,0,1),this}scale(e,t){return tp(`Matrix3: .scale() is deprecated. Use .makeScale() instead.`),this.premultiply(vp.makeScale(e,t)),this}rotate(e){return tp(`Matrix3: .rotate() is deprecated. Use .makeRotation() instead.`),this.premultiply(vp.makeRotation(-e)),this}translate(e,t){return tp(`Matrix3: .translate() is deprecated. Use .makeTranslation() instead.`),this.premultiply(vp.makeTranslation(e,t)),this}makeTranslation(e,t){return e.isVector2?this.set(1,0,e.x,0,1,e.y,0,0,1):this.set(1,0,e,0,1,t,0,0,1),this}makeRotation(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,-n,0,n,t,0,0,0,1),this}makeScale(e,t){return this.set(e,0,0,0,t,0,0,0,1),this}equals(e){let t=this.elements,n=e.elements;for(let e=0;e<9;e++)if(t[e]!==n[e])return!1;return!0}fromArray(e,t=0){for(let n=0;n<9;n++)this.elements[n]=e[n+t];return this}toArray(e=[],t=0){let n=this.elements;return e[t]=n[0],e[t+1]=n[1],e[t+2]=n[2],e[t+3]=n[3],e[t+4]=n[4],e[t+5]=n[5],e[t+6]=n[6],e[t+7]=n[7],e[t+8]=n[8],e}clone(){return new this.constructor().fromArray(this.elements)}},vp=new Q,yp=new Q().set(.4123908,.3575843,.1804808,.212639,.7151687,.0721923,.0193308,.1191948,.9505322),bp=new Q().set(3.2409699,-1.5373832,-.4986108,-.9692436,1.8759675,.0415551,.0556301,-.203977,1.0569715);function xp(){let e={enabled:!0,workingColorSpace:Vf,spaces:{},convert:function(e,t,n){return this.enabled===!1||t===n||!t||!n?e:(this.spaces[t].transfer===`srgb`&&(e.r=Cp(e.r),e.g=Cp(e.g),e.b=Cp(e.b)),this.spaces[t].primaries!==this.spaces[n].primaries&&(e.applyMatrix3(this.spaces[t].toXYZ),e.applyMatrix3(this.spaces[n].fromXYZ)),this.spaces[n].transfer===`srgb`&&(e.r=wp(e.r),e.g=wp(e.g),e.b=wp(e.b)),e)},workingToColorSpace:function(e,t){return this.convert(e,this.workingColorSpace,t)},colorSpaceToWorking:function(e,t){return this.convert(e,t,this.workingColorSpace)},getPrimaries:function(e){return this.spaces[e].primaries},getTransfer:function(e){return e===``?Hf:this.spaces[e].transfer},getToneMappingMode:function(e){return this.spaces[e].outputColorSpaceConfig.toneMappingMode||`standard`},getLuminanceCoefficients:function(e,t=this.workingColorSpace){return e.fromArray(this.spaces[t].luminanceCoefficients)},define:function(e){Object.assign(this.spaces,e)},_getMatrix:function(e,t,n){return e.copy(this.spaces[t].toXYZ).multiply(this.spaces[n].fromXYZ)},_getDrawingBufferColorSpace:function(e){return this.spaces[e].outputColorSpaceConfig.drawingBufferColorSpace},_getUnpackColorSpace:function(e=this.workingColorSpace){return this.spaces[e].workingColorSpaceConfig.unpackColorSpace},fromWorkingColorSpace:function(t,n){return tp(`ColorManagement: .fromWorkingColorSpace() has been renamed to .workingToColorSpace().`),e.workingToColorSpace(t,n)},toWorkingColorSpace:function(t,n){return tp(`ColorManagement: .toWorkingColorSpace() has been renamed to .colorSpaceToWorking().`),e.colorSpaceToWorking(t,n)}},t=[.64,.33,.3,.6,.15,.06],n=[.2126,.7152,.0722],r=[.3127,.329];return e.define({[Vf]:{primaries:t,whitePoint:r,transfer:Hf,toXYZ:yp,fromXYZ:bp,luminanceCoefficients:n,workingColorSpaceConfig:{unpackColorSpace:Bf},outputColorSpaceConfig:{drawingBufferColorSpace:Bf}},[Bf]:{primaries:t,whitePoint:r,transfer:Uf,toXYZ:yp,fromXYZ:bp,luminanceCoefficients:n,outputColorSpaceConfig:{drawingBufferColorSpace:Bf}}}),e}var Sp=xp();function Cp(e){return e<.04045?e*.0773993808:(e*.9478672986+.0521327014)**2.4}function wp(e){return e<.0031308?e*12.92:1.055*e**.41666-.055}var Tp,Ep=class{static getDataURL(e,t=`image/png`){if(/^data:/i.test(e.src)||typeof HTMLCanvasElement>`u`)return e.src;let n;if(e instanceof HTMLCanvasElement)n=e;else{Tp===void 0&&(Tp=Yf(`canvas`)),Tp.width=e.width,Tp.height=e.height;let t=Tp.getContext(`2d`);e instanceof ImageData?t.putImageData(e,0,0):t.drawImage(e,0,0,e.width,e.height),n=Tp}return n.toDataURL(t)}static sRGBToLinear(e){if(typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap){let t=Yf(`canvas`);t.width=e.width,t.height=e.height;let n=t.getContext(`2d`);n.drawImage(e,0,0,e.width,e.height);let r=n.getImageData(0,0,e.width,e.height),i=r.data;for(let e=0;e<i.length;e++)i[e]=Cp(i[e]/255)*255;return n.putImageData(r,0,0),t}else if(e.data){let t=e.data.slice(0);for(let e=0;e<t.length;e++)t instanceof Uint8Array||t instanceof Uint8ClampedArray?t[e]=Math.floor(Cp(t[e]/255)*255):t[e]=Cp(t[e]);return{data:t,width:e.width,height:e.height}}else return Y(`ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied.`),e}},Dp=0,Op=class{constructor(e=null){this.isSource=!0,Object.defineProperty(this,"id",{value:Dp++}),this.uuid=cp(),this.data=e,this.dataReady=!0,this.version=0}getSize(e){let t=this.data;return typeof HTMLVideoElement<`u`&&t instanceof HTMLVideoElement?e.set(t.videoWidth,t.videoHeight,0):typeof VideoFrame<`u`&&t instanceof VideoFrame?e.set(t.displayWidth,t.displayHeight,0):t===null?e.set(0,0,0):e.set(t.width,t.height,t.depth||0),e}set needsUpdate(e){e===!0&&this.version++}toJSON(e){let t=e===void 0||typeof e==`string`;if(!t&&e.images[this.uuid]!==void 0)return e.images[this.uuid];let n={uuid:this.uuid,url:``},r=this.data;if(r!==null){let e;if(Array.isArray(r)){e=[];for(let t=0,n=r.length;t<n;t++)r[t].isDataTexture?e.push(kp(r[t].image)):e.push(kp(r[t]))}else e=kp(r);n.url=e}return t||(e.images[this.uuid]=n),n}};function kp(e){return typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap?Ep.getDataURL(e):e.data?{data:Array.from(e.data),width:e.width,height:e.height,type:e.data.constructor.name}:(Y(`Texture: Unable to serialize Texture.`),{})}var Ap=0,jp=new Z,Mp=class e extends ip{constructor(t=e.DEFAULT_IMAGE,n=e.DEFAULT_MAPPING,r=vd,i=vd,a=Cd,o=Td,s=Vd,c=Ed,l=e.DEFAULT_ANISOTROPY,u=``){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:Ap++}),this.uuid=cp(),this.name=``,this.source=new Op(t),this.mipmaps=[],this.mapping=n,this.channel=0,this.wrapS=r,this.wrapT=i,this.magFilter=a,this.minFilter=o,this.anisotropy=l,this.format=s,this.internalFormat=null,this.type=c,this.offset=new mp(0,0),this.repeat=new mp(1,1),this.center=new mp(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new Q,this.generateMipmaps=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,this.colorSpace=u,this.userData={},this.updateRanges=[],this.version=0,this.onUpdate=null,this.renderTarget=null,this.isRenderTargetTexture=!1,this.isArrayTexture=!!(t&&t.depth&&t.depth>1),this.pmremVersion=0,this.normalized=!1}get width(){return this.source.getSize(jp).x}get height(){return this.source.getSize(jp).y}get depth(){return this.source.getSize(jp).z}get image(){return this.source.data}set image(e){this.source.data=e}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}clone(){return new this.constructor().copy(this)}copy(e){return this.name=e.name,this.source=e.source,this.mipmaps=e.mipmaps.slice(0),this.mapping=e.mapping,this.channel=e.channel,this.wrapS=e.wrapS,this.wrapT=e.wrapT,this.magFilter=e.magFilter,this.minFilter=e.minFilter,this.anisotropy=e.anisotropy,this.format=e.format,this.internalFormat=e.internalFormat,this.type=e.type,this.normalized=e.normalized,this.offset.copy(e.offset),this.repeat.copy(e.repeat),this.center.copy(e.center),this.rotation=e.rotation,this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrix.copy(e.matrix),this.generateMipmaps=e.generateMipmaps,this.premultiplyAlpha=e.premultiplyAlpha,this.flipY=e.flipY,this.unpackAlignment=e.unpackAlignment,this.colorSpace=e.colorSpace,this.renderTarget=e.renderTarget,this.isRenderTargetTexture=e.isRenderTargetTexture,this.isArrayTexture=e.isArrayTexture,this.userData=JSON.parse(JSON.stringify(e.userData)),this.needsUpdate=!0,this}setValues(e){for(let t in e){let n=e[t];if(n===void 0){Y(`Texture.setValues(): parameter '${t}' has value of undefined.`);continue}let r=this[t];if(r===void 0){Y(`Texture.setValues(): property '${t}' does not exist.`);continue}r&&n&&r.isVector2&&n.isVector2||r&&n&&r.isVector3&&n.isVector3||r&&n&&r.isMatrix3&&n.isMatrix3?r.copy(n):this[t]=n}}toJSON(e){let t=e===void 0||typeof e==`string`;if(!t&&e.textures[this.uuid]!==void 0)return e.textures[this.uuid];let n={metadata:{version:4.7,type:`Texture`,generator:`Texture.toJSON`},uuid:this.uuid,name:this.name,image:this.source.toJSON(e).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,normalized:this.normalized,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(n.userData=this.userData),t||(e.textures[this.uuid]=n),n}dispose(){this.dispatchEvent({type:`dispose`})}transformUv(e){if(this.mapping!==300)return e;if(e.applyMatrix3(this.matrix),e.x<0||e.x>1)switch(this.wrapS){case _d:e.x-=Math.floor(e.x);break;case vd:e.x=e.x<0?0:1;break;case yd:Math.abs(Math.floor(e.x)%2)===1?e.x=Math.ceil(e.x)-e.x:e.x-=Math.floor(e.x);break}if(e.y<0||e.y>1)switch(this.wrapT){case _d:e.y-=Math.floor(e.y);break;case vd:e.y=e.y<0?0:1;break;case yd:Math.abs(Math.floor(e.y)%2)===1?e.y=Math.ceil(e.y)-e.y:e.y-=Math.floor(e.y);break}return this.flipY&&(e.y=1-e.y),e}set needsUpdate(e){e===!0&&(this.version++,this.source.needsUpdate=!0)}set needsPMREMUpdate(e){e===!0&&this.pmremVersion++}};Mp.DEFAULT_IMAGE=null,Mp.DEFAULT_MAPPING=300,Mp.DEFAULT_ANISOTROPY=1;var Np=class e{static{e.prototype.isVector4=!0}constructor(e=0,t=0,n=0,r=1){this.x=e,this.y=t,this.z=n,this.w=r}get width(){return this.z}set width(e){this.z=e}get height(){return this.w}set height(e){this.w=e}set(e,t,n,r){return this.x=e,this.y=t,this.z=n,this.w=r,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this.w=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setW(e){return this.w=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;case 3:this.w=t;break;default:throw Error(`THREE.Vector4: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw Error(`THREE.Vector4: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this.w=e.w===void 0?1:e.w,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this.w+=e.w,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this.w+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this.w=e.w+t.w,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this.w+=e.w*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this.w-=e.w,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this.w-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this.w=e.w-t.w,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this.w*=e.w,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this.w*=e,this}applyMatrix4(e){let t=this.x,n=this.y,r=this.z,i=this.w,a=e.elements;return this.x=a[0]*t+a[4]*n+a[8]*r+a[12]*i,this.y=a[1]*t+a[5]*n+a[9]*r+a[13]*i,this.z=a[2]*t+a[6]*n+a[10]*r+a[14]*i,this.w=a[3]*t+a[7]*n+a[11]*r+a[15]*i,this}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this.w/=e.w,this}divideScalar(e){return this.multiplyScalar(1/e)}setAxisAngleFromQuaternion(e){this.w=2*Math.acos(e.w);let t=Math.sqrt(1-e.w*e.w);return t<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=e.x/t,this.y=e.y/t,this.z=e.z/t),this}setAxisAngleFromRotationMatrix(e){let t,n,r,i,a=.01,o=.1,s=e.elements,c=s[0],l=s[4],u=s[8],d=s[1],f=s[5],p=s[9],m=s[2],h=s[6],g=s[10];if(Math.abs(l-d)<a&&Math.abs(u-m)<a&&Math.abs(p-h)<a){if(Math.abs(l+d)<o&&Math.abs(u+m)<o&&Math.abs(p+h)<o&&Math.abs(c+f+g-3)<o)return this.set(1,0,0,0),this;t=Math.PI;let e=(c+1)/2,s=(f+1)/2,_=(g+1)/2,v=(l+d)/4,y=(u+m)/4,b=(p+h)/4;return e>s&&e>_?e<a?(n=0,r=.707106781,i=.707106781):(n=Math.sqrt(e),r=v/n,i=y/n):s>_?s<a?(n=.707106781,r=0,i=.707106781):(r=Math.sqrt(s),n=v/r,i=b/r):_<a?(n=.707106781,r=.707106781,i=0):(i=Math.sqrt(_),n=y/i,r=b/i),this.set(n,r,i,t),this}let _=Math.sqrt((h-p)*(h-p)+(u-m)*(u-m)+(d-l)*(d-l));return Math.abs(_)<.001&&(_=1),this.x=(h-p)/_,this.y=(u-m)/_,this.z=(d-l)/_,this.w=Math.acos((c+f+g-1)/2),this}setFromMatrixPosition(e){let t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this.w=t[15],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this.w=Math.min(this.w,e.w),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this.w=Math.max(this.w,e.w),this}clamp(e,t){return this.x=lp(this.x,e.x,t.x),this.y=lp(this.y,e.y,t.y),this.z=lp(this.z,e.z,t.z),this.w=lp(this.w,e.w,t.w),this}clampScalar(e,t){return this.x=lp(this.x,e,t),this.y=lp(this.y,e,t),this.z=lp(this.z,e,t),this.w=lp(this.w,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(lp(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z+this.w*e.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this.w+=(e.w-this.w)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this.z=e.z+(t.z-e.z)*n,this.w=e.w+(t.w-e.w)*n,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z&&e.w===this.w}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this.w=e[t+3],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e[t+3]=this.w,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this.w=e.getW(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}},Pp=class extends ip{constructor(e=1,t=1,n={}){super(),n=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:Cd,depthBuffer:!0,stencilBuffer:!1,resolveDepthBuffer:!0,resolveStencilBuffer:!0,depthTexture:null,samples:0,count:1,depth:1,multiview:!1,useArrayDepthTexture:!1},n),this.isRenderTarget=!0,this.width=e,this.height=t,this.depth=n.depth,this.scissor=new Np(0,0,e,t),this.scissorTest=!1,this.viewport=new Np(0,0,e,t),this.textures=[];let r=new Mp({width:e,height:t,depth:n.depth}),i=n.count;for(let e=0;e<i;e++)this.textures[e]=r.clone(),this.textures[e].isRenderTargetTexture=!0,this.textures[e].renderTarget=this;this._setTextureOptions(n),this.depthBuffer=n.depthBuffer,this.stencilBuffer=n.stencilBuffer,this.resolveDepthBuffer=n.resolveDepthBuffer,this.resolveStencilBuffer=n.resolveStencilBuffer,this._depthTexture=null,this.depthTexture=n.depthTexture,this.samples=n.samples,this.multiview=n.multiview,this.useArrayDepthTexture=n.useArrayDepthTexture}_setTextureOptions(e={}){let t={minFilter:Cd,generateMipmaps:!1,flipY:!1,internalFormat:null};e.mapping!==void 0&&(t.mapping=e.mapping),e.wrapS!==void 0&&(t.wrapS=e.wrapS),e.wrapT!==void 0&&(t.wrapT=e.wrapT),e.wrapR!==void 0&&(t.wrapR=e.wrapR),e.magFilter!==void 0&&(t.magFilter=e.magFilter),e.minFilter!==void 0&&(t.minFilter=e.minFilter),e.format!==void 0&&(t.format=e.format),e.type!==void 0&&(t.type=e.type),e.anisotropy!==void 0&&(t.anisotropy=e.anisotropy),e.colorSpace!==void 0&&(t.colorSpace=e.colorSpace),e.flipY!==void 0&&(t.flipY=e.flipY),e.generateMipmaps!==void 0&&(t.generateMipmaps=e.generateMipmaps),e.internalFormat!==void 0&&(t.internalFormat=e.internalFormat);for(let e=0;e<this.textures.length;e++)this.textures[e].setValues(t)}get texture(){return this.textures[0]}set texture(e){this.textures[0]=e}set depthTexture(e){this._depthTexture!==null&&(this._depthTexture.renderTarget=null),e!==null&&(e.renderTarget=this),this._depthTexture=e}get depthTexture(){return this._depthTexture}setSize(e,t,n=1){if(this.width!==e||this.height!==t||this.depth!==n){this.width=e,this.height=t,this.depth=n;for(let r=0,i=this.textures.length;r<i;r++)this.textures[r].image.width=e,this.textures[r].image.height=t,this.textures[r].image.depth=n,this.textures[r].isData3DTexture!==!0&&(this.textures[r].isArrayTexture=this.textures[r].image.depth>1);this.dispose()}this.viewport.set(0,0,e,t),this.scissor.set(0,0,e,t)}clone(){return new this.constructor().copy(this)}copy(e){this.width=e.width,this.height=e.height,this.depth=e.depth,this.scissor.copy(e.scissor),this.scissorTest=e.scissorTest,this.viewport.copy(e.viewport),this.textures.length=0;for(let t=0,n=e.textures.length;t<n;t++){this.textures[t]=e.textures[t].clone(),this.textures[t].isRenderTargetTexture=!0,this.textures[t].renderTarget=this;let n=Object.assign({},e.textures[t].image);this.textures[t].source=new Op(n)}return this.depthBuffer=e.depthBuffer,this.stencilBuffer=e.stencilBuffer,this.resolveDepthBuffer=e.resolveDepthBuffer,this.resolveStencilBuffer=e.resolveStencilBuffer,e.depthTexture!==null&&(this.depthTexture=e.depthTexture.clone()),this.samples=e.samples,this.multiview=e.multiview,this.useArrayDepthTexture=e.useArrayDepthTexture,this}dispose(){this.dispatchEvent({type:`dispose`})}},Fp=class extends Pp{constructor(e=1,t=1,n={}){super(e,t,n),this.isWebGLRenderTarget=!0}},Ip=class extends Mp{constructor(e=null,t=1,n=1,r=1){super(null),this.isDataArrayTexture=!0,this.image={data:e,width:t,height:n,depth:r},this.magFilter=bd,this.minFilter=bd,this.wrapR=vd,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1,this.layerUpdates=new Set}addLayerUpdate(e){this.layerUpdates.add(e)}clearLayerUpdates(){this.layerUpdates.clear()}},Lp=class extends Mp{constructor(e=null,t=1,n=1,r=1){super(null),this.isData3DTexture=!0,this.image={data:e,width:t,height:n,depth:r},this.magFilter=bd,this.minFilter=bd,this.wrapR=vd,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}},Rp=class e{static{e.prototype.isMatrix4=!0}constructor(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h){this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],e!==void 0&&this.set(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h)}set(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h){let g=this.elements;return g[0]=e,g[4]=t,g[8]=n,g[12]=r,g[1]=i,g[5]=a,g[9]=o,g[13]=s,g[2]=c,g[6]=l,g[10]=u,g[14]=d,g[3]=f,g[7]=p,g[11]=m,g[15]=h,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new e().fromArray(this.elements)}copy(e){let t=this.elements,n=e.elements;return t[0]=n[0],t[1]=n[1],t[2]=n[2],t[3]=n[3],t[4]=n[4],t[5]=n[5],t[6]=n[6],t[7]=n[7],t[8]=n[8],t[9]=n[9],t[10]=n[10],t[11]=n[11],t[12]=n[12],t[13]=n[13],t[14]=n[14],t[15]=n[15],this}copyPosition(e){let t=this.elements,n=e.elements;return t[12]=n[12],t[13]=n[13],t[14]=n[14],this}setFromMatrix3(e){let t=e.elements;return this.set(t[0],t[3],t[6],0,t[1],t[4],t[7],0,t[2],t[5],t[8],0,0,0,0,1),this}extractBasis(e,t,n){return this.determinantAffine()===0?(e.set(1,0,0),t.set(0,1,0),n.set(0,0,1),this):(e.setFromMatrixColumn(this,0),t.setFromMatrixColumn(this,1),n.setFromMatrixColumn(this,2),this)}makeBasis(e,t,n){return this.set(e.x,t.x,n.x,0,e.y,t.y,n.y,0,e.z,t.z,n.z,0,0,0,0,1),this}extractRotation(e){if(e.determinantAffine()===0)return this.identity();let t=this.elements,n=e.elements,r=1/zp.setFromMatrixColumn(e,0).length(),i=1/zp.setFromMatrixColumn(e,1).length(),a=1/zp.setFromMatrixColumn(e,2).length();return t[0]=n[0]*r,t[1]=n[1]*r,t[2]=n[2]*r,t[3]=0,t[4]=n[4]*i,t[5]=n[5]*i,t[6]=n[6]*i,t[7]=0,t[8]=n[8]*a,t[9]=n[9]*a,t[10]=n[10]*a,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromEuler(e){let t=this.elements,n=e.x,r=e.y,i=e.z,a=Math.cos(n),o=Math.sin(n),s=Math.cos(r),c=Math.sin(r),l=Math.cos(i),u=Math.sin(i);if(e.order===`XYZ`){let e=a*l,n=a*u,r=o*l,i=o*u;t[0]=s*l,t[4]=-s*u,t[8]=c,t[1]=n+r*c,t[5]=e-i*c,t[9]=-o*s,t[2]=i-e*c,t[6]=r+n*c,t[10]=a*s}else if(e.order===`YXZ`){let e=s*l,n=s*u,r=c*l,i=c*u;t[0]=e+i*o,t[4]=r*o-n,t[8]=a*c,t[1]=a*u,t[5]=a*l,t[9]=-o,t[2]=n*o-r,t[6]=i+e*o,t[10]=a*s}else if(e.order===`ZXY`){let e=s*l,n=s*u,r=c*l,i=c*u;t[0]=e-i*o,t[4]=-a*u,t[8]=r+n*o,t[1]=n+r*o,t[5]=a*l,t[9]=i-e*o,t[2]=-a*c,t[6]=o,t[10]=a*s}else if(e.order===`ZYX`){let e=a*l,n=a*u,r=o*l,i=o*u;t[0]=s*l,t[4]=r*c-n,t[8]=e*c+i,t[1]=s*u,t[5]=i*c+e,t[9]=n*c-r,t[2]=-c,t[6]=o*s,t[10]=a*s}else if(e.order===`YZX`){let e=a*s,n=a*c,r=o*s,i=o*c;t[0]=s*l,t[4]=i-e*u,t[8]=r*u+n,t[1]=u,t[5]=a*l,t[9]=-o*l,t[2]=-c*l,t[6]=n*u+r,t[10]=e-i*u}else if(e.order===`XZY`){let e=a*s,n=a*c,r=o*s,i=o*c;t[0]=s*l,t[4]=-u,t[8]=c*l,t[1]=e*u+i,t[5]=a*l,t[9]=n*u-r,t[2]=r*u-n,t[6]=o*l,t[10]=i*u+e}return t[3]=0,t[7]=0,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromQuaternion(e){return this.compose(Vp,e,Hp)}lookAt(e,t,n){let r=this.elements;return Gp.subVectors(e,t),Gp.lengthSq()===0&&(Gp.z=1),Gp.normalize(),Up.crossVectors(n,Gp),Up.lengthSq()===0&&(Math.abs(n.z)===1?Gp.x+=1e-4:Gp.z+=1e-4,Gp.normalize(),Up.crossVectors(n,Gp)),Up.normalize(),Wp.crossVectors(Gp,Up),r[0]=Up.x,r[4]=Wp.x,r[8]=Gp.x,r[1]=Up.y,r[5]=Wp.y,r[9]=Gp.y,r[2]=Up.z,r[6]=Wp.z,r[10]=Gp.z,this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){let n=e.elements,r=t.elements,i=this.elements,a=n[0],o=n[4],s=n[8],c=n[12],l=n[1],u=n[5],d=n[9],f=n[13],p=n[2],m=n[6],h=n[10],g=n[14],_=n[3],v=n[7],y=n[11],b=n[15],x=r[0],S=r[4],C=r[8],w=r[12],T=r[1],E=r[5],D=r[9],O=r[13],k=r[2],A=r[6],j=r[10],M=r[14],N=r[3],P=r[7],ee=r[11],te=r[15];return i[0]=a*x+o*T+s*k+c*N,i[4]=a*S+o*E+s*A+c*P,i[8]=a*C+o*D+s*j+c*ee,i[12]=a*w+o*O+s*M+c*te,i[1]=l*x+u*T+d*k+f*N,i[5]=l*S+u*E+d*A+f*P,i[9]=l*C+u*D+d*j+f*ee,i[13]=l*w+u*O+d*M+f*te,i[2]=p*x+m*T+h*k+g*N,i[6]=p*S+m*E+h*A+g*P,i[10]=p*C+m*D+h*j+g*ee,i[14]=p*w+m*O+h*M+g*te,i[3]=_*x+v*T+y*k+b*N,i[7]=_*S+v*E+y*A+b*P,i[11]=_*C+v*D+y*j+b*ee,i[15]=_*w+v*O+y*M+b*te,this}multiplyScalar(e){let t=this.elements;return t[0]*=e,t[4]*=e,t[8]*=e,t[12]*=e,t[1]*=e,t[5]*=e,t[9]*=e,t[13]*=e,t[2]*=e,t[6]*=e,t[10]*=e,t[14]*=e,t[3]*=e,t[7]*=e,t[11]*=e,t[15]*=e,this}determinant(){let e=this.elements,t=e[0],n=e[4],r=e[8],i=e[12],a=e[1],o=e[5],s=e[9],c=e[13],l=e[2],u=e[6],d=e[10],f=e[14],p=e[3],m=e[7],h=e[11],g=e[15],_=s*f-c*d,v=o*f-c*u,y=o*d-s*u,b=a*f-c*l,x=a*d-s*l,S=a*u-o*l;return t*(m*_-h*v+g*y)-n*(p*_-h*b+g*x)+r*(p*v-m*b+g*S)-i*(p*y-m*x+h*S)}determinantAffine(){let e=this.elements,t=e[0],n=e[4],r=e[8],i=e[1],a=e[5],o=e[9],s=e[2],c=e[6],l=e[10];return t*(a*l-o*c)-n*(i*l-o*s)+r*(i*c-a*s)}transpose(){let e=this.elements,t;return t=e[1],e[1]=e[4],e[4]=t,t=e[2],e[2]=e[8],e[8]=t,t=e[6],e[6]=e[9],e[9]=t,t=e[3],e[3]=e[12],e[12]=t,t=e[7],e[7]=e[13],e[13]=t,t=e[11],e[11]=e[14],e[14]=t,this}setPosition(e,t,n){let r=this.elements;return e.isVector3?(r[12]=e.x,r[13]=e.y,r[14]=e.z):(r[12]=e,r[13]=t,r[14]=n),this}invert(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8],u=e[9],d=e[10],f=e[11],p=e[12],m=e[13],h=e[14],g=e[15],_=t*o-n*a,v=t*s-r*a,y=t*c-i*a,b=n*s-r*o,x=n*c-i*o,S=r*c-i*s,C=l*m-u*p,w=l*h-d*p,T=l*g-f*p,E=u*h-d*m,D=u*g-f*m,O=d*g-f*h,k=_*O-v*D+y*E+b*T-x*w+S*C;if(k===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);let A=1/k;return e[0]=(o*O-s*D+c*E)*A,e[1]=(r*D-n*O-i*E)*A,e[2]=(m*S-h*x+g*b)*A,e[3]=(d*x-u*S-f*b)*A,e[4]=(s*T-a*O-c*w)*A,e[5]=(t*O-r*T+i*w)*A,e[6]=(h*y-p*S-g*v)*A,e[7]=(l*S-d*y+f*v)*A,e[8]=(a*D-o*T+c*C)*A,e[9]=(n*T-t*D-i*C)*A,e[10]=(p*x-m*y+g*_)*A,e[11]=(u*y-l*x-f*_)*A,e[12]=(o*w-a*E-s*C)*A,e[13]=(t*E-n*w+r*C)*A,e[14]=(m*v-p*b-h*_)*A,e[15]=(l*b-u*v+d*_)*A,this}scale(e){let t=this.elements,n=e.x,r=e.y,i=e.z;return t[0]*=n,t[4]*=r,t[8]*=i,t[1]*=n,t[5]*=r,t[9]*=i,t[2]*=n,t[6]*=r,t[10]*=i,t[3]*=n,t[7]*=r,t[11]*=i,this}getMaxScaleOnAxis(){let e=this.elements,t=e[0]*e[0]+e[1]*e[1]+e[2]*e[2],n=e[4]*e[4]+e[5]*e[5]+e[6]*e[6],r=e[8]*e[8]+e[9]*e[9]+e[10]*e[10];return Math.sqrt(Math.max(t,n,r))}makeTranslation(e,t,n){return e.isVector3?this.set(1,0,0,e.x,0,1,0,e.y,0,0,1,e.z,0,0,0,1):this.set(1,0,0,e,0,1,0,t,0,0,1,n,0,0,0,1),this}makeRotationX(e){let t=Math.cos(e),n=Math.sin(e);return this.set(1,0,0,0,0,t,-n,0,0,n,t,0,0,0,0,1),this}makeRotationY(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,0,n,0,0,1,0,0,-n,0,t,0,0,0,0,1),this}makeRotationZ(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,-n,0,0,n,t,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(e,t){let n=Math.cos(t),r=Math.sin(t),i=1-n,a=e.x,o=e.y,s=e.z,c=i*a,l=i*o;return this.set(c*a+n,c*o-r*s,c*s+r*o,0,c*o+r*s,l*o+n,l*s-r*a,0,c*s-r*o,l*s+r*a,i*s*s+n,0,0,0,0,1),this}makeScale(e,t,n){return this.set(e,0,0,0,0,t,0,0,0,0,n,0,0,0,0,1),this}makeShear(e,t,n,r,i,a){return this.set(1,n,i,0,e,1,a,0,t,r,1,0,0,0,0,1),this}compose(e,t,n){let r=this.elements,i=t._x,a=t._y,o=t._z,s=t._w,c=i+i,l=a+a,u=o+o,d=i*c,f=i*l,p=i*u,m=a*l,h=a*u,g=o*u,_=s*c,v=s*l,y=s*u,b=n.x,x=n.y,S=n.z;return r[0]=(1-(m+g))*b,r[1]=(f+y)*b,r[2]=(p-v)*b,r[3]=0,r[4]=(f-y)*x,r[5]=(1-(d+g))*x,r[6]=(h+_)*x,r[7]=0,r[8]=(p+v)*S,r[9]=(h-_)*S,r[10]=(1-(d+m))*S,r[11]=0,r[12]=e.x,r[13]=e.y,r[14]=e.z,r[15]=1,this}decompose(e,t,n){let r=this.elements;e.x=r[12],e.y=r[13],e.z=r[14];let i=this.determinantAffine();if(i===0)return n.set(1,1,1),t.identity(),this;let a=zp.set(r[0],r[1],r[2]).length(),o=zp.set(r[4],r[5],r[6]).length(),s=zp.set(r[8],r[9],r[10]).length();i<0&&(a=-a),Bp.copy(this);let c=1/a,l=1/o,u=1/s;return Bp.elements[0]*=c,Bp.elements[1]*=c,Bp.elements[2]*=c,Bp.elements[4]*=l,Bp.elements[5]*=l,Bp.elements[6]*=l,Bp.elements[8]*=u,Bp.elements[9]*=u,Bp.elements[10]*=u,t.setFromRotationMatrix(Bp),n.x=a,n.y=o,n.z=s,this}makePerspective(e,t,n,r,i,a,o=Kf,s=!1){let c=this.elements,l=2*i/(t-e),u=2*i/(n-r),d=(t+e)/(t-e),f=(n+r)/(n-r),p,m;if(s)p=i/(a-i),m=a*i/(a-i);else if(o===2e3)p=-(a+i)/(a-i),m=-2*a*i/(a-i);else if(o===2001)p=-a/(a-i),m=-a*i/(a-i);else throw Error(`THREE.Matrix4.makePerspective(): Invalid coordinate system: `+o);return c[0]=l,c[4]=0,c[8]=d,c[12]=0,c[1]=0,c[5]=u,c[9]=f,c[13]=0,c[2]=0,c[6]=0,c[10]=p,c[14]=m,c[3]=0,c[7]=0,c[11]=-1,c[15]=0,this}makeOrthographic(e,t,n,r,i,a,o=Kf,s=!1){let c=this.elements,l=2/(t-e),u=2/(n-r),d=-(t+e)/(t-e),f=-(n+r)/(n-r),p,m;if(s)p=1/(a-i),m=a/(a-i);else if(o===2e3)p=-2/(a-i),m=-(a+i)/(a-i);else if(o===2001)p=-1/(a-i),m=-i/(a-i);else throw Error(`THREE.Matrix4.makeOrthographic(): Invalid coordinate system: `+o);return c[0]=l,c[4]=0,c[8]=0,c[12]=d,c[1]=0,c[5]=u,c[9]=0,c[13]=f,c[2]=0,c[6]=0,c[10]=p,c[14]=m,c[3]=0,c[7]=0,c[11]=0,c[15]=1,this}equals(e){let t=this.elements,n=e.elements;for(let e=0;e<16;e++)if(t[e]!==n[e])return!1;return!0}fromArray(e,t=0){for(let n=0;n<16;n++)this.elements[n]=e[n+t];return this}toArray(e=[],t=0){let n=this.elements;return e[t]=n[0],e[t+1]=n[1],e[t+2]=n[2],e[t+3]=n[3],e[t+4]=n[4],e[t+5]=n[5],e[t+6]=n[6],e[t+7]=n[7],e[t+8]=n[8],e[t+9]=n[9],e[t+10]=n[10],e[t+11]=n[11],e[t+12]=n[12],e[t+13]=n[13],e[t+14]=n[14],e[t+15]=n[15],e}},zp=new Z,Bp=new Rp,Vp=new Z(0,0,0),Hp=new Z(1,1,1),Up=new Z,Wp=new Z,Gp=new Z,Kp=new Rp,qp=new hp,Jp=class e{constructor(t=0,n=0,r=0,i=e.DEFAULT_ORDER){this.isEuler=!0,this._x=t,this._y=n,this._z=r,this._order=i}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get order(){return this._order}set order(e){this._order=e,this._onChangeCallback()}set(e,t,n,r=this._order){return this._x=e,this._y=t,this._z=n,this._order=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(e){return this._x=e._x,this._y=e._y,this._z=e._z,this._order=e._order,this._onChangeCallback(),this}setFromRotationMatrix(e,t=this._order,n=!0){let r=e.elements,i=r[0],a=r[4],o=r[8],s=r[1],c=r[5],l=r[9],u=r[2],d=r[6],f=r[10];switch(t){case`XYZ`:this._y=Math.asin(lp(o,-1,1)),Math.abs(o)<.9999999?(this._x=Math.atan2(-l,f),this._z=Math.atan2(-a,i)):(this._x=Math.atan2(d,c),this._z=0);break;case`YXZ`:this._x=Math.asin(-lp(l,-1,1)),Math.abs(l)<.9999999?(this._y=Math.atan2(o,f),this._z=Math.atan2(s,c)):(this._y=Math.atan2(-u,i),this._z=0);break;case`ZXY`:this._x=Math.asin(lp(d,-1,1)),Math.abs(d)<.9999999?(this._y=Math.atan2(-u,f),this._z=Math.atan2(-a,c)):(this._y=0,this._z=Math.atan2(s,i));break;case`ZYX`:this._y=Math.asin(-lp(u,-1,1)),Math.abs(u)<.9999999?(this._x=Math.atan2(d,f),this._z=Math.atan2(s,i)):(this._x=0,this._z=Math.atan2(-a,c));break;case`YZX`:this._z=Math.asin(lp(s,-1,1)),Math.abs(s)<.9999999?(this._x=Math.atan2(-l,c),this._y=Math.atan2(-u,i)):(this._x=0,this._y=Math.atan2(o,f));break;case`XZY`:this._z=Math.asin(-lp(a,-1,1)),Math.abs(a)<.9999999?(this._x=Math.atan2(d,c),this._y=Math.atan2(o,i)):(this._x=Math.atan2(-l,f),this._y=0);break;default:Y(`Euler: .setFromRotationMatrix() encountered an unknown order: `+t)}return this._order=t,n===!0&&this._onChangeCallback(),this}setFromQuaternion(e,t,n){return Kp.makeRotationFromQuaternion(e),this.setFromRotationMatrix(Kp,t,n)}setFromVector3(e,t=this._order){return this.set(e.x,e.y,e.z,t)}reorder(e){return qp.setFromEuler(this),this.setFromQuaternion(qp,e)}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._order===this._order}fromArray(e){return this._x=e[0],this._y=e[1],this._z=e[2],e[3]!==void 0&&(this._order=e[3]),this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._order,e}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}};Jp.DEFAULT_ORDER=`XYZ`;var Yp=class{constructor(){this.mask=1}set(e){this.mask=(1<<e|0)>>>0}enable(e){this.mask|=1<<e|0}enableAll(){this.mask=-1}toggle(e){this.mask^=1<<e|0}disable(e){this.mask&=~(1<<e|0)}disableAll(){this.mask=0}test(e){return(this.mask&e.mask)!==0}isEnabled(e){return(this.mask&(1<<e|0))!=0}},Xp=0,Zp=new Z,Qp=new hp,$p=new Rp,em=new Z,tm=new Z,nm=new Z,rm=new hp,im=new Z(1,0,0),am=new Z(0,1,0),om=new Z(0,0,1),sm={type:`added`},cm={type:`removed`},lm={type:`childadded`,child:null},um={type:`childremoved`,child:null},dm=class e extends ip{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:Xp++}),this.uuid=cp(),this.name=``,this.type=`Object3D`,this.parent=null,this.children=[],this.up=e.DEFAULT_UP.clone();let t=new Z,n=new Jp,r=new hp,i=new Z(1,1,1);function a(){r.setFromEuler(n,!1)}function o(){n.setFromQuaternion(r,void 0,!1)}n._onChange(a),r._onChange(o),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:t},rotation:{configurable:!0,enumerable:!0,value:n},quaternion:{configurable:!0,enumerable:!0,value:r},scale:{configurable:!0,enumerable:!0,value:i},modelViewMatrix:{value:new Rp},normalMatrix:{value:new Q}}),this.matrix=new Rp,this.matrixWorld=new Rp,this.matrixAutoUpdate=e.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=e.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new Yp,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.customDepthMaterial=void 0,this.customDistanceMaterial=void 0,this.static=!1,this.userData={},this.pivot=null}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(e){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(e),this.matrix.decompose(this.position,this.quaternion,this.scale)}applyQuaternion(e){return this.quaternion.premultiply(e),this}setRotationFromAxisAngle(e,t){this.quaternion.setFromAxisAngle(e,t)}setRotationFromEuler(e){this.quaternion.setFromEuler(e,!0)}setRotationFromMatrix(e){this.quaternion.setFromRotationMatrix(e)}setRotationFromQuaternion(e){this.quaternion.copy(e)}rotateOnAxis(e,t){return Qp.setFromAxisAngle(e,t),this.quaternion.multiply(Qp),this}rotateOnWorldAxis(e,t){return Qp.setFromAxisAngle(e,t),this.quaternion.premultiply(Qp),this}rotateX(e){return this.rotateOnAxis(im,e)}rotateY(e){return this.rotateOnAxis(am,e)}rotateZ(e){return this.rotateOnAxis(om,e)}translateOnAxis(e,t){return Zp.copy(e).applyQuaternion(this.quaternion),this.position.add(Zp.multiplyScalar(t)),this}translateX(e){return this.translateOnAxis(im,e)}translateY(e){return this.translateOnAxis(am,e)}translateZ(e){return this.translateOnAxis(om,e)}localToWorld(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4(this.matrixWorld)}worldToLocal(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4($p.copy(this.matrixWorld).invert())}lookAt(e,t,n){e.isVector3?em.copy(e):em.set(e,t,n);let r=this.parent;this.updateWorldMatrix(!0,!1),tm.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?$p.lookAt(tm,em,this.up):$p.lookAt(em,tm,this.up),this.quaternion.setFromRotationMatrix($p),r&&($p.extractRotation(r.matrixWorld),Qp.setFromRotationMatrix($p),this.quaternion.premultiply(Qp.invert()))}add(e){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.add(arguments[e]);return this}return e===this?(X(`Object3D.add: object can't be added as a child of itself.`,e),this):(e&&e.isObject3D?(e.removeFromParent(),e.parent=this,this.children.push(e),e.dispatchEvent(sm),lm.child=e,this.dispatchEvent(lm),lm.child=null):X(`Object3D.add: object not an instance of THREE.Object3D.`,e),this)}remove(e){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.remove(arguments[e]);return this}let t=this.children.indexOf(e);return t!==-1&&(e.parent=null,this.children.splice(t,1),e.dispatchEvent(cm),um.child=e,this.dispatchEvent(um),um.child=null),this}removeFromParent(){let e=this.parent;return e!==null&&e.remove(this),this}clear(){return this.remove(...this.children)}attach(e){return this.updateWorldMatrix(!0,!1),$p.copy(this.matrixWorld).invert(),e.parent!==null&&(e.parent.updateWorldMatrix(!0,!1),$p.multiply(e.parent.matrixWorld)),e.applyMatrix4($p),e.removeFromParent(),e.parent=this,this.children.push(e),e.updateWorldMatrix(!1,!0),e.dispatchEvent(sm),lm.child=e,this.dispatchEvent(lm),lm.child=null,this}getObjectById(e){return this.getObjectByProperty(`id`,e)}getObjectByName(e){return this.getObjectByProperty(`name`,e)}getObjectByProperty(e,t){if(this[e]===t)return this;for(let n=0,r=this.children.length;n<r;n++){let r=this.children[n].getObjectByProperty(e,t);if(r!==void 0)return r}}getObjectsByProperty(e,t,n=[]){this[e]===t&&n.push(this);let r=this.children;for(let i=0,a=r.length;i<a;i++)r[i].getObjectsByProperty(e,t,n);return n}getWorldPosition(e){return this.updateWorldMatrix(!0,!1),e.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(tm,e,nm),e}getWorldScale(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(tm,rm,e),e}getWorldDirection(e){this.updateWorldMatrix(!0,!1);let t=this.matrixWorld.elements;return e.set(t[8],t[9],t[10]).normalize()}raycast(){}traverse(e){e(this);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].traverse(e)}traverseVisible(e){if(this.visible===!1)return;e(this);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].traverseVisible(e)}traverseAncestors(e){let t=this.parent;t!==null&&(e(t),t.traverseAncestors(e))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale);let e=this.pivot;if(e!==null){let t=e.x,n=e.y,r=e.z,i=this.matrix.elements;i[12]+=t-i[0]*t-i[4]*n-i[8]*r,i[13]+=n-i[1]*t-i[5]*n-i[9]*r,i[14]+=r-i[2]*t-i[6]*n-i[10]*r}this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(e){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||e)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,e=!0);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].updateMatrixWorld(e)}updateWorldMatrix(e,t,n=!1){let r=this.parent;if(e===!0&&r!==null&&r.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||n)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,n=!0),t===!0){let e=this.children;for(let t=0,r=e.length;t<r;t++)e[t].updateWorldMatrix(!1,!0,n)}}toJSON(e){let t=e===void 0||typeof e==`string`,n={};t&&(e={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},n.metadata={version:4.7,type:`Object`,generator:`Object3D.toJSON`});let r={};r.uuid=this.uuid,r.type=this.type,this.name!==``&&(r.name=this.name),this.castShadow===!0&&(r.castShadow=!0),this.receiveShadow===!0&&(r.receiveShadow=!0),this.visible===!1&&(r.visible=!1),this.frustumCulled===!1&&(r.frustumCulled=!1),this.renderOrder!==0&&(r.renderOrder=this.renderOrder),this.static!==!1&&(r.static=this.static),Object.keys(this.userData).length>0&&(r.userData=this.userData),r.layers=this.layers.mask,r.matrix=this.matrix.toArray(),r.up=this.up.toArray(),this.pivot!==null&&(r.pivot=this.pivot.toArray()),this.matrixAutoUpdate===!1&&(r.matrixAutoUpdate=!1),this.morphTargetDictionary!==void 0&&(r.morphTargetDictionary=Object.assign({},this.morphTargetDictionary)),this.morphTargetInfluences!==void 0&&(r.morphTargetInfluences=this.morphTargetInfluences.slice()),this.isInstancedMesh&&(r.type=`InstancedMesh`,r.count=this.count,r.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(r.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(r.type=`BatchedMesh`,r.perObjectFrustumCulled=this.perObjectFrustumCulled,r.sortObjects=this.sortObjects,r.drawRanges=this._drawRanges,r.reservedRanges=this._reservedRanges,r.geometryInfo=this._geometryInfo.map(e=>({...e,boundingBox:e.boundingBox?e.boundingBox.toJSON():void 0,boundingSphere:e.boundingSphere?e.boundingSphere.toJSON():void 0})),r.instanceInfo=this._instanceInfo.map(e=>({...e})),r.availableInstanceIds=this._availableInstanceIds.slice(),r.availableGeometryIds=this._availableGeometryIds.slice(),r.nextIndexStart=this._nextIndexStart,r.nextVertexStart=this._nextVertexStart,r.geometryCount=this._geometryCount,r.maxInstanceCount=this._maxInstanceCount,r.maxVertexCount=this._maxVertexCount,r.maxIndexCount=this._maxIndexCount,r.geometryInitialized=this._geometryInitialized,r.matricesTexture=this._matricesTexture.toJSON(e),r.indirectTexture=this._indirectTexture.toJSON(e),this._colorsTexture!==null&&(r.colorsTexture=this._colorsTexture.toJSON(e)),this.boundingSphere!==null&&(r.boundingSphere=this.boundingSphere.toJSON()),this.boundingBox!==null&&(r.boundingBox=this.boundingBox.toJSON()));function i(t,n){return t[n.uuid]===void 0&&(t[n.uuid]=n.toJSON(e)),n.uuid}if(this.isScene)this.background&&(this.background.isColor?r.background=this.background.toJSON():this.background.isTexture&&(r.background=this.background.toJSON(e).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(r.environment=this.environment.toJSON(e).uuid);else if(this.isMesh||this.isLine||this.isPoints){r.geometry=i(e.geometries,this.geometry);let t=this.geometry.parameters;if(t!==void 0&&t.shapes!==void 0){let n=t.shapes;if(Array.isArray(n))for(let t=0,r=n.length;t<r;t++){let r=n[t];i(e.shapes,r)}else i(e.shapes,n)}}if(this.isSkinnedMesh&&(r.bindMode=this.bindMode,r.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(i(e.skeletons,this.skeleton),r.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){let t=[];for(let n=0,r=this.material.length;n<r;n++)t.push(i(e.materials,this.material[n]));r.material=t}else r.material=i(e.materials,this.material);if(this.children.length>0){r.children=[];for(let t=0;t<this.children.length;t++)r.children.push(this.children[t].toJSON(e).object)}if(this.animations.length>0){r.animations=[];for(let t=0;t<this.animations.length;t++){let n=this.animations[t];r.animations.push(i(e.animations,n))}}if(t){let t=a(e.geometries),r=a(e.materials),i=a(e.textures),o=a(e.images),s=a(e.shapes),c=a(e.skeletons),l=a(e.animations),u=a(e.nodes);t.length>0&&(n.geometries=t),r.length>0&&(n.materials=r),i.length>0&&(n.textures=i),o.length>0&&(n.images=o),s.length>0&&(n.shapes=s),c.length>0&&(n.skeletons=c),l.length>0&&(n.animations=l),u.length>0&&(n.nodes=u)}return n.object=r,n;function a(e){let t=[];for(let n in e){let r=e[n];delete r.metadata,t.push(r)}return t}}clone(e){return new this.constructor().copy(this,e)}copy(e,t=!0){if(this.name=e.name,this.up.copy(e.up),this.position.copy(e.position),this.rotation.order=e.rotation.order,this.quaternion.copy(e.quaternion),this.scale.copy(e.scale),this.pivot=e.pivot===null?null:e.pivot.clone(),this.matrix.copy(e.matrix),this.matrixWorld.copy(e.matrixWorld),this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrixWorldAutoUpdate=e.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=e.matrixWorldNeedsUpdate,this.layers.mask=e.layers.mask,this.visible=e.visible,this.castShadow=e.castShadow,this.receiveShadow=e.receiveShadow,this.frustumCulled=e.frustumCulled,this.renderOrder=e.renderOrder,this.static=e.static,this.animations=e.animations.slice(),this.userData=JSON.parse(JSON.stringify(e.userData)),t===!0)for(let t=0;t<e.children.length;t++){let n=e.children[t];this.add(n.clone())}return this}};dm.DEFAULT_UP=new Z(0,1,0),dm.DEFAULT_MATRIX_AUTO_UPDATE=!0,dm.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;var fm=class extends dm{constructor(){super(),this.isGroup=!0,this.type=`Group`}},pm={type:`move`},mm=class{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new fm,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new fm,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new Z,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new Z),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new fm,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new Z,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new Z,this._grip.eventsEnabled=!1),this._grip}dispatchEvent(e){return this._targetRay!==null&&this._targetRay.dispatchEvent(e),this._grip!==null&&this._grip.dispatchEvent(e),this._hand!==null&&this._hand.dispatchEvent(e),this}connect(e){if(e&&e.hand){let t=this._hand;if(t)for(let n of e.hand.values())this._getHandJoint(t,n)}return this.dispatchEvent({type:`connected`,data:e}),this}disconnect(e){return this.dispatchEvent({type:`disconnected`,data:e}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(e,t,n){let r=null,i=null,a=null,o=this._targetRay,s=this._grip,c=this._hand;if(e&&t.session.visibilityState!==`visible-blurred`){if(c&&e.hand){a=!0;for(let r of e.hand.values()){let e=t.getJointPose(r,n),i=this._getHandJoint(c,r);e!==null&&(i.matrix.fromArray(e.transform.matrix),i.matrix.decompose(i.position,i.rotation,i.scale),i.matrixWorldNeedsUpdate=!0,i.jointRadius=e.radius),i.visible=e!==null}let r=c.joints[`index-finger-tip`],i=c.joints[`thumb-tip`],o=r.position.distanceTo(i.position);c.inputState.pinching&&o>.025?(c.inputState.pinching=!1,this.dispatchEvent({type:`pinchend`,handedness:e.handedness,target:this})):!c.inputState.pinching&&o<=.015&&(c.inputState.pinching=!0,this.dispatchEvent({type:`pinchstart`,handedness:e.handedness,target:this}))}else s!==null&&e.gripSpace&&(i=t.getPose(e.gripSpace,n),i!==null&&(s.matrix.fromArray(i.transform.matrix),s.matrix.decompose(s.position,s.rotation,s.scale),s.matrixWorldNeedsUpdate=!0,i.linearVelocity?(s.hasLinearVelocity=!0,s.linearVelocity.copy(i.linearVelocity)):s.hasLinearVelocity=!1,i.angularVelocity?(s.hasAngularVelocity=!0,s.angularVelocity.copy(i.angularVelocity)):s.hasAngularVelocity=!1,s.eventsEnabled&&s.dispatchEvent({type:`gripUpdated`,data:e,target:this})));o!==null&&(r=t.getPose(e.targetRaySpace,n),r===null&&i!==null&&(r=i),r!==null&&(o.matrix.fromArray(r.transform.matrix),o.matrix.decompose(o.position,o.rotation,o.scale),o.matrixWorldNeedsUpdate=!0,r.linearVelocity?(o.hasLinearVelocity=!0,o.linearVelocity.copy(r.linearVelocity)):o.hasLinearVelocity=!1,r.angularVelocity?(o.hasAngularVelocity=!0,o.angularVelocity.copy(r.angularVelocity)):o.hasAngularVelocity=!1,this.dispatchEvent(pm)))}return o!==null&&(o.visible=r!==null),s!==null&&(s.visible=i!==null),c!==null&&(c.visible=a!==null),this}_getHandJoint(e,t){if(e.joints[t.jointName]===void 0){let n=new fm;n.matrixAutoUpdate=!1,n.visible=!1,e.joints[t.jointName]=n,e.add(n)}return e.joints[t.jointName]}},hm={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},gm={h:0,s:0,l:0},_m={h:0,s:0,l:0};function vm(e,t,n){return n<0&&(n+=1),n>1&&--n,n<1/6?e+(t-e)*6*n:n<1/2?t:n<2/3?e+(t-e)*6*(2/3-n):e}var ym=class{constructor(e,t,n){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(e,t,n)}set(e,t,n){if(t===void 0&&n===void 0){let t=e;t&&t.isColor?this.copy(t):typeof t==`number`?this.setHex(t):typeof t==`string`&&this.setStyle(t)}else this.setRGB(e,t,n);return this}setScalar(e){return this.r=e,this.g=e,this.b=e,this}setHex(e,t=Bf){return e=Math.floor(e),this.r=(e>>16&255)/255,this.g=(e>>8&255)/255,this.b=(e&255)/255,Sp.colorSpaceToWorking(this,t),this}setRGB(e,t,n,r=Sp.workingColorSpace){return this.r=e,this.g=t,this.b=n,Sp.colorSpaceToWorking(this,r),this}setHSL(e,t,n,r=Sp.workingColorSpace){if(e=up(e,1),t=lp(t,0,1),n=lp(n,0,1),t===0)this.r=this.g=this.b=n;else{let r=n<=.5?n*(1+t):n+t-n*t,i=2*n-r;this.r=vm(i,r,e+1/3),this.g=vm(i,r,e),this.b=vm(i,r,e-1/3)}return Sp.colorSpaceToWorking(this,r),this}setStyle(e,t=Bf){function n(t){t!==void 0&&parseFloat(t)<1&&Y(`Color: Alpha component of `+e+` will be ignored.`)}let r;if(r=/^(\w+)\(([^\)]*)\)/.exec(e)){let i,a=r[1],o=r[2];switch(a){case`rgb`:case`rgba`:if(i=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setRGB(Math.min(255,parseInt(i[1],10))/255,Math.min(255,parseInt(i[2],10))/255,Math.min(255,parseInt(i[3],10))/255,t);if(i=/^\s*(\d+)\%\s*,\s*(\d+)\%\s*,\s*(\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setRGB(Math.min(100,parseInt(i[1],10))/100,Math.min(100,parseInt(i[2],10))/100,Math.min(100,parseInt(i[3],10))/100,t);break;case`hsl`:case`hsla`:if(i=/^\s*(\d*\.?\d+)\s*,\s*(\d*\.?\d+)\%\s*,\s*(\d*\.?\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setHSL(parseFloat(i[1])/360,parseFloat(i[2])/100,parseFloat(i[3])/100,t);break;default:Y(`Color: Unknown color model `+e)}}else if(r=/^\#([A-Fa-f\d]+)$/.exec(e)){let n=r[1],i=n.length;if(i===3)return this.setRGB(parseInt(n.charAt(0),16)/15,parseInt(n.charAt(1),16)/15,parseInt(n.charAt(2),16)/15,t);if(i===6)return this.setHex(parseInt(n,16),t);Y(`Color: Invalid hex color `+e)}else if(e&&e.length>0)return this.setColorName(e,t);return this}setColorName(e,t=Bf){let n=hm[e.toLowerCase()];return n===void 0?Y(`Color: Unknown color `+e):this.setHex(n,t),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(e){return this.r=e.r,this.g=e.g,this.b=e.b,this}copySRGBToLinear(e){return this.r=Cp(e.r),this.g=Cp(e.g),this.b=Cp(e.b),this}copyLinearToSRGB(e){return this.r=wp(e.r),this.g=wp(e.g),this.b=wp(e.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(e=Bf){return Sp.workingToColorSpace(bm.copy(this),e),Math.round(lp(bm.r*255,0,255))*65536+Math.round(lp(bm.g*255,0,255))*256+Math.round(lp(bm.b*255,0,255))}getHexString(e=Bf){return(`000000`+this.getHex(e).toString(16)).slice(-6)}getHSL(e,t=Sp.workingColorSpace){Sp.workingToColorSpace(bm.copy(this),t);let n=bm.r,r=bm.g,i=bm.b,a=Math.max(n,r,i),o=Math.min(n,r,i),s,c,l=(o+a)/2;if(o===a)s=0,c=0;else{let e=a-o;switch(c=l<=.5?e/(a+o):e/(2-a-o),a){case n:s=(r-i)/e+(r<i?6:0);break;case r:s=(i-n)/e+2;break;case i:s=(n-r)/e+4;break}s/=6}return e.h=s,e.s=c,e.l=l,e}getRGB(e,t=Sp.workingColorSpace){return Sp.workingToColorSpace(bm.copy(this),t),e.r=bm.r,e.g=bm.g,e.b=bm.b,e}getStyle(e=Bf){Sp.workingToColorSpace(bm.copy(this),e);let t=bm.r,n=bm.g,r=bm.b;return e===`srgb`?`rgb(${Math.round(t*255)},${Math.round(n*255)},${Math.round(r*255)})`:`color(${e} ${t.toFixed(3)} ${n.toFixed(3)} ${r.toFixed(3)})`}offsetHSL(e,t,n){return this.getHSL(gm),this.setHSL(gm.h+e,gm.s+t,gm.l+n)}add(e){return this.r+=e.r,this.g+=e.g,this.b+=e.b,this}addColors(e,t){return this.r=e.r+t.r,this.g=e.g+t.g,this.b=e.b+t.b,this}addScalar(e){return this.r+=e,this.g+=e,this.b+=e,this}sub(e){return this.r=Math.max(0,this.r-e.r),this.g=Math.max(0,this.g-e.g),this.b=Math.max(0,this.b-e.b),this}multiply(e){return this.r*=e.r,this.g*=e.g,this.b*=e.b,this}multiplyScalar(e){return this.r*=e,this.g*=e,this.b*=e,this}lerp(e,t){return this.r+=(e.r-this.r)*t,this.g+=(e.g-this.g)*t,this.b+=(e.b-this.b)*t,this}lerpColors(e,t,n){return this.r=e.r+(t.r-e.r)*n,this.g=e.g+(t.g-e.g)*n,this.b=e.b+(t.b-e.b)*n,this}lerpHSL(e,t){this.getHSL(gm),e.getHSL(_m);let n=dp(gm.h,_m.h,t),r=dp(gm.s,_m.s,t),i=dp(gm.l,_m.l,t);return this.setHSL(n,r,i),this}setFromVector3(e){return this.r=e.x,this.g=e.y,this.b=e.z,this}applyMatrix3(e){let t=this.r,n=this.g,r=this.b,i=e.elements;return this.r=i[0]*t+i[3]*n+i[6]*r,this.g=i[1]*t+i[4]*n+i[7]*r,this.b=i[2]*t+i[5]*n+i[8]*r,this}equals(e){return e.r===this.r&&e.g===this.g&&e.b===this.b}fromArray(e,t=0){return this.r=e[t],this.g=e[t+1],this.b=e[t+2],this}toArray(e=[],t=0){return e[t]=this.r,e[t+1]=this.g,e[t+2]=this.b,e}fromBufferAttribute(e,t){return this.r=e.getX(t),this.g=e.getY(t),this.b=e.getZ(t),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}},bm=new ym;ym.NAMES=hm;var xm=class extends dm{constructor(){super(),this.isScene=!0,this.type=`Scene`,this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.backgroundRotation=new Jp,this.environmentIntensity=1,this.environmentRotation=new Jp,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}copy(e,t){return super.copy(e,t),e.background!==null&&(this.background=e.background.clone()),e.environment!==null&&(this.environment=e.environment.clone()),e.fog!==null&&(this.fog=e.fog.clone()),this.backgroundBlurriness=e.backgroundBlurriness,this.backgroundIntensity=e.backgroundIntensity,this.backgroundRotation.copy(e.backgroundRotation),this.environmentIntensity=e.environmentIntensity,this.environmentRotation.copy(e.environmentRotation),e.overrideMaterial!==null&&(this.overrideMaterial=e.overrideMaterial.clone()),this.matrixAutoUpdate=e.matrixAutoUpdate,this}toJSON(e){let t=super.toJSON(e);return this.fog!==null&&(t.object.fog=this.fog.toJSON()),this.backgroundBlurriness>0&&(t.object.backgroundBlurriness=this.backgroundBlurriness),this.backgroundIntensity!==1&&(t.object.backgroundIntensity=this.backgroundIntensity),t.object.backgroundRotation=this.backgroundRotation.toArray(),this.environmentIntensity!==1&&(t.object.environmentIntensity=this.environmentIntensity),t.object.environmentRotation=this.environmentRotation.toArray(),t}},Sm=new Z,Cm=new Z,wm=new Z,Tm=new Z,Em=new Z,Dm=new Z,Om=new Z,km=new Z,Am=new Z,jm=new Z,Mm=new Np,Nm=new Np,Pm=new Np,Fm=class e{constructor(e=new Z,t=new Z,n=new Z){this.a=e,this.b=t,this.c=n}static getNormal(e,t,n,r){r.subVectors(n,t),Sm.subVectors(e,t),r.cross(Sm);let i=r.lengthSq();return i>0?r.multiplyScalar(1/Math.sqrt(i)):r.set(0,0,0)}static getBarycoord(e,t,n,r,i){Sm.subVectors(r,t),Cm.subVectors(n,t),wm.subVectors(e,t);let a=Sm.dot(Sm),o=Sm.dot(Cm),s=Sm.dot(wm),c=Cm.dot(Cm),l=Cm.dot(wm),u=a*c-o*o;if(u===0)return i.set(0,0,0),null;let d=1/u,f=(c*s-o*l)*d,p=(a*l-o*s)*d;return i.set(1-f-p,p,f)}static containsPoint(e,t,n,r){return this.getBarycoord(e,t,n,r,Tm)===null?!1:Tm.x>=0&&Tm.y>=0&&Tm.x+Tm.y<=1}static getInterpolation(e,t,n,r,i,a,o,s){return this.getBarycoord(e,t,n,r,Tm)===null?(s.x=0,s.y=0,`z`in s&&(s.z=0),`w`in s&&(s.w=0),null):(s.setScalar(0),s.addScaledVector(i,Tm.x),s.addScaledVector(a,Tm.y),s.addScaledVector(o,Tm.z),s)}static getInterpolatedAttribute(e,t,n,r,i,a){return Mm.setScalar(0),Nm.setScalar(0),Pm.setScalar(0),Mm.fromBufferAttribute(e,t),Nm.fromBufferAttribute(e,n),Pm.fromBufferAttribute(e,r),a.setScalar(0),a.addScaledVector(Mm,i.x),a.addScaledVector(Nm,i.y),a.addScaledVector(Pm,i.z),a}static isFrontFacing(e,t,n,r){return Sm.subVectors(n,t),Cm.subVectors(e,t),Sm.cross(Cm).dot(r)<0}set(e,t,n){return this.a.copy(e),this.b.copy(t),this.c.copy(n),this}setFromPointsAndIndices(e,t,n,r){return this.a.copy(e[t]),this.b.copy(e[n]),this.c.copy(e[r]),this}setFromAttributeAndIndices(e,t,n,r){return this.a.fromBufferAttribute(e,t),this.b.fromBufferAttribute(e,n),this.c.fromBufferAttribute(e,r),this}clone(){return new this.constructor().copy(this)}copy(e){return this.a.copy(e.a),this.b.copy(e.b),this.c.copy(e.c),this}getArea(){return Sm.subVectors(this.c,this.b),Cm.subVectors(this.a,this.b),Sm.cross(Cm).length()*.5}getMidpoint(e){return e.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(t){return e.getNormal(this.a,this.b,this.c,t)}getPlane(e){return e.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(t,n){return e.getBarycoord(t,this.a,this.b,this.c,n)}getInterpolation(t,n,r,i,a){return e.getInterpolation(t,this.a,this.b,this.c,n,r,i,a)}containsPoint(t){return e.containsPoint(t,this.a,this.b,this.c)}isFrontFacing(t){return e.isFrontFacing(this.a,this.b,this.c,t)}intersectsBox(e){return e.intersectsTriangle(this)}closestPointToPoint(e,t){let n=this.a,r=this.b,i=this.c,a,o;Em.subVectors(r,n),Dm.subVectors(i,n),km.subVectors(e,n);let s=Em.dot(km),c=Dm.dot(km);if(s<=0&&c<=0)return t.copy(n);Am.subVectors(e,r);let l=Em.dot(Am),u=Dm.dot(Am);if(l>=0&&u<=l)return t.copy(r);let d=s*u-l*c;if(d<=0&&s>=0&&l<=0)return a=s/(s-l),t.copy(n).addScaledVector(Em,a);jm.subVectors(e,i);let f=Em.dot(jm),p=Dm.dot(jm);if(p>=0&&f<=p)return t.copy(i);let m=f*c-s*p;if(m<=0&&c>=0&&p<=0)return o=c/(c-p),t.copy(n).addScaledVector(Dm,o);let h=l*p-f*u;if(h<=0&&u-l>=0&&f-p>=0)return Om.subVectors(i,r),o=(u-l)/(u-l+(f-p)),t.copy(r).addScaledVector(Om,o);let g=1/(h+m+d);return a=m*g,o=d*g,t.copy(n).addScaledVector(Em,a).addScaledVector(Dm,o)}equals(e){return e.a.equals(this.a)&&e.b.equals(this.b)&&e.c.equals(this.c)}},Im=class{constructor(e=new Z(1/0,1/0,1/0),t=new Z(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=e,this.max=t}set(e,t){return this.min.copy(e),this.max.copy(t),this}setFromArray(e){this.makeEmpty();for(let t=0,n=e.length;t<n;t+=3)this.expandByPoint(Rm.fromArray(e,t));return this}setFromBufferAttribute(e){this.makeEmpty();for(let t=0,n=e.count;t<n;t++)this.expandByPoint(Rm.fromBufferAttribute(e,t));return this}setFromPoints(e){this.makeEmpty();for(let t=0,n=e.length;t<n;t++)this.expandByPoint(e[t]);return this}setFromCenterAndSize(e,t){let n=Rm.copy(t).multiplyScalar(.5);return this.min.copy(e).sub(n),this.max.copy(e).add(n),this}setFromObject(e,t=!1){return this.makeEmpty(),this.expandByObject(e,t)}clone(){return new this.constructor().copy(this)}copy(e){return this.min.copy(e.min),this.max.copy(e.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(e){return this.isEmpty()?e.set(0,0,0):e.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(e){return this.isEmpty()?e.set(0,0,0):e.subVectors(this.max,this.min)}expandByPoint(e){return this.min.min(e),this.max.max(e),this}expandByVector(e){return this.min.sub(e),this.max.add(e),this}expandByScalar(e){return this.min.addScalar(-e),this.max.addScalar(e),this}expandByObject(e,t=!1){e.updateWorldMatrix(!1,!1);let n=e.geometry;if(n!==void 0){let r=n.getAttribute(`position`);if(t===!0&&r!==void 0&&e.isInstancedMesh!==!0)for(let t=0,n=r.count;t<n;t++)e.isMesh===!0?e.getVertexPosition(t,Rm):Rm.fromBufferAttribute(r,t),Rm.applyMatrix4(e.matrixWorld),this.expandByPoint(Rm);else e.boundingBox===void 0?(n.boundingBox===null&&n.computeBoundingBox(),zm.copy(n.boundingBox)):(e.boundingBox===null&&e.computeBoundingBox(),zm.copy(e.boundingBox)),zm.applyMatrix4(e.matrixWorld),this.union(zm)}let r=e.children;for(let e=0,n=r.length;e<n;e++)this.expandByObject(r[e],t);return this}containsPoint(e){return e.x>=this.min.x&&e.x<=this.max.x&&e.y>=this.min.y&&e.y<=this.max.y&&e.z>=this.min.z&&e.z<=this.max.z}containsBox(e){return this.min.x<=e.min.x&&e.max.x<=this.max.x&&this.min.y<=e.min.y&&e.max.y<=this.max.y&&this.min.z<=e.min.z&&e.max.z<=this.max.z}getParameter(e,t){return t.set((e.x-this.min.x)/(this.max.x-this.min.x),(e.y-this.min.y)/(this.max.y-this.min.y),(e.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(e){return e.max.x>=this.min.x&&e.min.x<=this.max.x&&e.max.y>=this.min.y&&e.min.y<=this.max.y&&e.max.z>=this.min.z&&e.min.z<=this.max.z}intersectsSphere(e){return this.clampPoint(e.center,Rm),Rm.distanceToSquared(e.center)<=e.radius*e.radius}intersectsPlane(e){let t,n;return e.normal.x>0?(t=e.normal.x*this.min.x,n=e.normal.x*this.max.x):(t=e.normal.x*this.max.x,n=e.normal.x*this.min.x),e.normal.y>0?(t+=e.normal.y*this.min.y,n+=e.normal.y*this.max.y):(t+=e.normal.y*this.max.y,n+=e.normal.y*this.min.y),e.normal.z>0?(t+=e.normal.z*this.min.z,n+=e.normal.z*this.max.z):(t+=e.normal.z*this.max.z,n+=e.normal.z*this.min.z),t<=-e.constant&&n>=-e.constant}intersectsTriangle(e){if(this.isEmpty())return!1;this.getCenter(Km),qm.subVectors(this.max,Km),Bm.subVectors(e.a,Km),Vm.subVectors(e.b,Km),Hm.subVectors(e.c,Km),Um.subVectors(Vm,Bm),Wm.subVectors(Hm,Vm),Gm.subVectors(Bm,Hm);let t=[0,-Um.z,Um.y,0,-Wm.z,Wm.y,0,-Gm.z,Gm.y,Um.z,0,-Um.x,Wm.z,0,-Wm.x,Gm.z,0,-Gm.x,-Um.y,Um.x,0,-Wm.y,Wm.x,0,-Gm.y,Gm.x,0];return!Xm(t,Bm,Vm,Hm,qm)||(t=[1,0,0,0,1,0,0,0,1],!Xm(t,Bm,Vm,Hm,qm))?!1:(Jm.crossVectors(Um,Wm),t=[Jm.x,Jm.y,Jm.z],Xm(t,Bm,Vm,Hm,qm))}clampPoint(e,t){return t.copy(e).clamp(this.min,this.max)}distanceToPoint(e){return this.clampPoint(e,Rm).distanceTo(e)}getBoundingSphere(e){return this.isEmpty()?e.makeEmpty():(this.getCenter(e.center),e.radius=this.getSize(Rm).length()*.5),e}intersect(e){return this.min.max(e.min),this.max.min(e.max),this.isEmpty()&&this.makeEmpty(),this}union(e){return this.min.min(e.min),this.max.max(e.max),this}applyMatrix4(e){return this.isEmpty()?this:(Lm[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(e),Lm[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(e),Lm[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(e),Lm[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(e),Lm[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(e),Lm[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(e),Lm[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(e),Lm[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(e),this.setFromPoints(Lm),this)}translate(e){return this.min.add(e),this.max.add(e),this}equals(e){return e.min.equals(this.min)&&e.max.equals(this.max)}toJSON(){return{min:this.min.toArray(),max:this.max.toArray()}}fromJSON(e){return this.min.fromArray(e.min),this.max.fromArray(e.max),this}},Lm=[new Z,new Z,new Z,new Z,new Z,new Z,new Z,new Z],Rm=new Z,zm=new Im,Bm=new Z,Vm=new Z,Hm=new Z,Um=new Z,Wm=new Z,Gm=new Z,Km=new Z,qm=new Z,Jm=new Z,Ym=new Z;function Xm(e,t,n,r,i){for(let a=0,o=e.length-3;a<=o;a+=3){Ym.fromArray(e,a);let o=i.x*Math.abs(Ym.x)+i.y*Math.abs(Ym.y)+i.z*Math.abs(Ym.z),s=t.dot(Ym),c=n.dot(Ym),l=r.dot(Ym);if(Math.max(-Math.max(s,c,l),Math.min(s,c,l))>o)return!1}return!0}var Zm=new Z,Qm=new mp,$m=0,eh=class extends ip{constructor(e,t,n=!1){if(super(),Array.isArray(e))throw TypeError(`THREE.BufferAttribute: array should be a Typed Array.`);this.isBufferAttribute=!0,Object.defineProperty(this,"id",{value:$m++}),this.name=``,this.array=e,this.itemSize=t,this.count=e===void 0?0:e.length/t,this.normalized=n,this.usage=Gf,this.updateRanges=[],this.gpuType=Md,this.version=0}onUploadCallback(){}set needsUpdate(e){e===!0&&this.version++}setUsage(e){return this.usage=e,this}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}copy(e){return this.name=e.name,this.array=new e.array.constructor(e.array),this.itemSize=e.itemSize,this.count=e.count,this.normalized=e.normalized,this.usage=e.usage,this.gpuType=e.gpuType,this}copyAt(e,t,n){e*=this.itemSize,n*=t.itemSize;for(let r=0,i=this.itemSize;r<i;r++)this.array[e+r]=t.array[n+r];return this}copyArray(e){return this.array.set(e),this}applyMatrix3(e){if(this.itemSize===2)for(let t=0,n=this.count;t<n;t++)Qm.fromBufferAttribute(this,t),Qm.applyMatrix3(e),this.setXY(t,Qm.x,Qm.y);else if(this.itemSize===3)for(let t=0,n=this.count;t<n;t++)Zm.fromBufferAttribute(this,t),Zm.applyMatrix3(e),this.setXYZ(t,Zm.x,Zm.y,Zm.z);return this}applyMatrix4(e){for(let t=0,n=this.count;t<n;t++)Zm.fromBufferAttribute(this,t),Zm.applyMatrix4(e),this.setXYZ(t,Zm.x,Zm.y,Zm.z);return this}applyNormalMatrix(e){for(let t=0,n=this.count;t<n;t++)Zm.fromBufferAttribute(this,t),Zm.applyNormalMatrix(e),this.setXYZ(t,Zm.x,Zm.y,Zm.z);return this}transformDirection(e){for(let t=0,n=this.count;t<n;t++)Zm.fromBufferAttribute(this,t),Zm.transformDirection(e),this.setXYZ(t,Zm.x,Zm.y,Zm.z);return this}set(e,t=0){return this.array.set(e,t),this}getComponent(e,t){let n=this.array[e*this.itemSize+t];return this.normalized&&(n=fp(n,this.array)),n}setComponent(e,t,n){return this.normalized&&(n=pp(n,this.array)),this.array[e*this.itemSize+t]=n,this}getX(e){let t=this.array[e*this.itemSize];return this.normalized&&(t=fp(t,this.array)),t}setX(e,t){return this.normalized&&(t=pp(t,this.array)),this.array[e*this.itemSize]=t,this}getY(e){let t=this.array[e*this.itemSize+1];return this.normalized&&(t=fp(t,this.array)),t}setY(e,t){return this.normalized&&(t=pp(t,this.array)),this.array[e*this.itemSize+1]=t,this}getZ(e){let t=this.array[e*this.itemSize+2];return this.normalized&&(t=fp(t,this.array)),t}setZ(e,t){return this.normalized&&(t=pp(t,this.array)),this.array[e*this.itemSize+2]=t,this}getW(e){let t=this.array[e*this.itemSize+3];return this.normalized&&(t=fp(t,this.array)),t}setW(e,t){return this.normalized&&(t=pp(t,this.array)),this.array[e*this.itemSize+3]=t,this}setXY(e,t,n){return e*=this.itemSize,this.normalized&&(t=pp(t,this.array),n=pp(n,this.array)),this.array[e+0]=t,this.array[e+1]=n,this}setXYZ(e,t,n,r){return e*=this.itemSize,this.normalized&&(t=pp(t,this.array),n=pp(n,this.array),r=pp(r,this.array)),this.array[e+0]=t,this.array[e+1]=n,this.array[e+2]=r,this}setXYZW(e,t,n,r,i){return e*=this.itemSize,this.normalized&&(t=pp(t,this.array),n=pp(n,this.array),r=pp(r,this.array),i=pp(i,this.array)),this.array[e+0]=t,this.array[e+1]=n,this.array[e+2]=r,this.array[e+3]=i,this}onUpload(e){return this.onUploadCallback=e,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){let e={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return this.name!==``&&(e.name=this.name),this.usage!==35044&&(e.usage=this.usage),e}dispose(){this.dispatchEvent({type:`dispose`})}},th=class extends eh{constructor(e,t,n){super(new Uint16Array(e),t,n)}},nh=class extends eh{constructor(e,t,n){super(new Uint32Array(e),t,n)}},rh=class extends eh{constructor(e,t,n){super(new Float32Array(e),t,n)}},ih=new Im,ah=new Z,oh=new Z,sh=class{constructor(e=new Z,t=-1){this.isSphere=!0,this.center=e,this.radius=t}set(e,t){return this.center.copy(e),this.radius=t,this}setFromPoints(e,t){let n=this.center;t===void 0?ih.setFromPoints(e).getCenter(n):n.copy(t);let r=0;for(let t=0,i=e.length;t<i;t++)r=Math.max(r,n.distanceToSquared(e[t]));return this.radius=Math.sqrt(r),this}copy(e){return this.center.copy(e.center),this.radius=e.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(e){return e.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(e){return e.distanceTo(this.center)-this.radius}intersectsSphere(e){let t=this.radius+e.radius;return e.center.distanceToSquared(this.center)<=t*t}intersectsBox(e){return e.intersectsSphere(this)}intersectsPlane(e){return Math.abs(e.distanceToPoint(this.center))<=this.radius}clampPoint(e,t){let n=this.center.distanceToSquared(e);return t.copy(e),n>this.radius*this.radius&&(t.sub(this.center).normalize(),t.multiplyScalar(this.radius).add(this.center)),t}getBoundingBox(e){return this.isEmpty()?(e.makeEmpty(),e):(e.set(this.center,this.center),e.expandByScalar(this.radius),e)}applyMatrix4(e){return this.center.applyMatrix4(e),this.radius*=e.getMaxScaleOnAxis(),this}translate(e){return this.center.add(e),this}expandByPoint(e){if(this.isEmpty())return this.center.copy(e),this.radius=0,this;ah.subVectors(e,this.center);let t=ah.lengthSq();if(t>this.radius*this.radius){let e=Math.sqrt(t),n=(e-this.radius)*.5;this.center.addScaledVector(ah,n/e),this.radius+=n}return this}union(e){return e.isEmpty()?this:this.isEmpty()?(this.copy(e),this):(this.center.equals(e.center)===!0?this.radius=Math.max(this.radius,e.radius):(oh.subVectors(e.center,this.center).setLength(e.radius),this.expandByPoint(ah.copy(e.center).add(oh)),this.expandByPoint(ah.copy(e.center).sub(oh))),this)}equals(e){return e.center.equals(this.center)&&e.radius===this.radius}clone(){return new this.constructor().copy(this)}toJSON(){return{radius:this.radius,center:this.center.toArray()}}fromJSON(e){return this.radius=e.radius,this.center.fromArray(e.center),this}},ch=0,lh=new Rp,uh=new dm,dh=new Z,fh=new Im,ph=new Im,mh=new Z,hh=class e extends ip{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:ch++}),this.uuid=cp(),this.name=``,this.type=`BufferGeometry`,this.index=null,this.indirect=null,this.indirectOffset=0,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={},this._transformed=!1}getIndex(){return this.index}setIndex(e){return Array.isArray(e)?this.index=new(qf(e)?nh:th)(e,1):this.index=e,this}setIndirect(e,t=0){return this.indirect=e,this.indirectOffset=t,this}getIndirect(){return this.indirect}getAttribute(e){return this.attributes[e]}setAttribute(e,t){return this.attributes[e]=t,this}deleteAttribute(e){return delete this.attributes[e],this}hasAttribute(e){return this.attributes[e]!==void 0}addGroup(e,t,n=0){this.groups.push({start:e,count:t,materialIndex:n})}clearGroups(){this.groups=[]}setDrawRange(e,t){this.drawRange.start=e,this.drawRange.count=t}applyMatrix4(e){let t=this.attributes.position;t!==void 0&&(t.applyMatrix4(e),t.needsUpdate=!0);let n=this.attributes.normal;if(n!==void 0){let t=new Q().getNormalMatrix(e);n.applyNormalMatrix(t),n.needsUpdate=!0}let r=this.attributes.tangent;return r!==void 0&&(r.transformDirection(e),r.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this._transformed=!0,this}applyQuaternion(e){return lh.makeRotationFromQuaternion(e),this.applyMatrix4(lh),this}rotateX(e){return lh.makeRotationX(e),this.applyMatrix4(lh),this}rotateY(e){return lh.makeRotationY(e),this.applyMatrix4(lh),this}rotateZ(e){return lh.makeRotationZ(e),this.applyMatrix4(lh),this}translate(e,t,n){return lh.makeTranslation(e,t,n),this.applyMatrix4(lh),this}scale(e,t,n){return lh.makeScale(e,t,n),this.applyMatrix4(lh),this}lookAt(e){return uh.lookAt(e),uh.updateMatrix(),this.applyMatrix4(uh.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(dh).negate(),this.translate(dh.x,dh.y,dh.z),this}setFromPoints(e){let t=this.getAttribute(`position`);if(t===void 0){let t=[];for(let n=0,r=e.length;n<r;n++){let r=e[n];t.push(r.x,r.y,r.z||0)}this.setAttribute(`position`,new rh(t,3))}else{let n=Math.min(e.length,t.count);for(let r=0;r<n;r++){let n=e[r];t.setXYZ(r,n.x,n.y,n.z||0)}e.length>t.count&&Y(`BufferGeometry: Buffer size too small for points data. Use .dispose() and create a new geometry.`),t.needsUpdate=!0}return this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new Im);let e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){X(`BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box.`,this),this.boundingBox.set(new Z(-1/0,-1/0,-1/0),new Z(1/0,1/0,1/0));return}if(e!==void 0){if(this.boundingBox.setFromBufferAttribute(e),t)for(let e=0,n=t.length;e<n;e++){let n=t[e];fh.setFromBufferAttribute(n),this.morphTargetsRelative?(mh.addVectors(this.boundingBox.min,fh.min),this.boundingBox.expandByPoint(mh),mh.addVectors(this.boundingBox.max,fh.max),this.boundingBox.expandByPoint(mh)):(this.boundingBox.expandByPoint(fh.min),this.boundingBox.expandByPoint(fh.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&X(`BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.`,this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new sh);let e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){X(`BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere.`,this),this.boundingSphere.set(new Z,1/0);return}if(e){let n=this.boundingSphere.center;if(fh.setFromBufferAttribute(e),t)for(let e=0,n=t.length;e<n;e++){let n=t[e];ph.setFromBufferAttribute(n),this.morphTargetsRelative?(mh.addVectors(fh.min,ph.min),fh.expandByPoint(mh),mh.addVectors(fh.max,ph.max),fh.expandByPoint(mh)):(fh.expandByPoint(ph.min),fh.expandByPoint(ph.max))}fh.getCenter(n);let r=0;for(let t=0,i=e.count;t<i;t++)mh.fromBufferAttribute(e,t),r=Math.max(r,n.distanceToSquared(mh));if(t)for(let i=0,a=t.length;i<a;i++){let a=t[i],o=this.morphTargetsRelative;for(let t=0,i=a.count;t<i;t++)mh.fromBufferAttribute(a,t),o&&(dh.fromBufferAttribute(e,t),mh.add(dh)),r=Math.max(r,n.distanceToSquared(mh))}this.boundingSphere.radius=Math.sqrt(r),isNaN(this.boundingSphere.radius)&&X(`BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.`,this)}}computeTangents(){let e=this.index,t=this.attributes;if(e===null||t.position===void 0||t.normal===void 0||t.uv===void 0){X(`BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)`);return}let n=t.position,r=t.normal,i=t.uv,a=this.getAttribute(`tangent`);(a===void 0||a.count!==n.count)&&(a=new eh(new Float32Array(4*n.count),4),this.setAttribute(`tangent`,a));let o=[],s=[];for(let e=0;e<n.count;e++)o[e]=new Z,s[e]=new Z;let c=new Z,l=new Z,u=new Z,d=new mp,f=new mp,p=new mp,m=new Z,h=new Z;function g(e,t,r){c.fromBufferAttribute(n,e),l.fromBufferAttribute(n,t),u.fromBufferAttribute(n,r),d.fromBufferAttribute(i,e),f.fromBufferAttribute(i,t),p.fromBufferAttribute(i,r),l.sub(c),u.sub(c),f.sub(d),p.sub(d);let a=1/(f.x*p.y-p.x*f.y);isFinite(a)&&(m.copy(l).multiplyScalar(p.y).addScaledVector(u,-f.y).multiplyScalar(a),h.copy(u).multiplyScalar(f.x).addScaledVector(l,-p.x).multiplyScalar(a),o[e].add(m),o[t].add(m),o[r].add(m),s[e].add(h),s[t].add(h),s[r].add(h))}let _=this.groups;_.length===0&&(_=[{start:0,count:e.count}]);for(let t=0,n=_.length;t<n;++t){let n=_[t],r=n.start,i=n.count;for(let t=r,n=r+i;t<n;t+=3)g(e.getX(t+0),e.getX(t+1),e.getX(t+2))}let v=new Z,y=new Z,b=new Z,x=new Z;function S(e){b.fromBufferAttribute(r,e),x.copy(b);let t=o[e];v.copy(t),v.sub(b.multiplyScalar(b.dot(t))).normalize(),y.crossVectors(x,t);let n=y.dot(s[e])<0?-1:1;a.setXYZW(e,v.x,v.y,v.z,n)}for(let t=0,n=_.length;t<n;++t){let n=_[t],r=n.start,i=n.count;for(let t=r,n=r+i;t<n;t+=3)S(e.getX(t+0)),S(e.getX(t+1)),S(e.getX(t+2))}this._transformed=!0}computeVertexNormals(){let e=this.index,t=this.getAttribute(`position`);if(t!==void 0){let n=this.getAttribute(`normal`);if(n===void 0||n.count!==t.count)n=new eh(new Float32Array(t.count*3),3),this.setAttribute(`normal`,n);else for(let e=0,t=n.count;e<t;e++)n.setXYZ(e,0,0,0);let r=new Z,i=new Z,a=new Z,o=new Z,s=new Z,c=new Z,l=new Z,u=new Z;if(e)for(let d=0,f=e.count;d<f;d+=3){let f=e.getX(d+0),p=e.getX(d+1),m=e.getX(d+2);r.fromBufferAttribute(t,f),i.fromBufferAttribute(t,p),a.fromBufferAttribute(t,m),l.subVectors(a,i),u.subVectors(r,i),l.cross(u),o.fromBufferAttribute(n,f),s.fromBufferAttribute(n,p),c.fromBufferAttribute(n,m),o.add(l),s.add(l),c.add(l),n.setXYZ(f,o.x,o.y,o.z),n.setXYZ(p,s.x,s.y,s.z),n.setXYZ(m,c.x,c.y,c.z)}else for(let e=0,o=t.count;e<o;e+=3)r.fromBufferAttribute(t,e+0),i.fromBufferAttribute(t,e+1),a.fromBufferAttribute(t,e+2),l.subVectors(a,i),u.subVectors(r,i),l.cross(u),n.setXYZ(e+0,l.x,l.y,l.z),n.setXYZ(e+1,l.x,l.y,l.z),n.setXYZ(e+2,l.x,l.y,l.z);this.normalizeNormals(),n.needsUpdate=!0}}normalizeNormals(){let e=this.attributes.normal;for(let t=0,n=e.count;t<n;t++)mh.fromBufferAttribute(e,t),mh.normalize(),e.setXYZ(t,mh.x,mh.y,mh.z)}toNonIndexed(){function t(e,t){let n=e.array,r=e.itemSize,i=e.normalized,a=new n.constructor(t.length*r),o=0,s=0;for(let i=0,c=t.length;i<c;i++){o=e.isInterleavedBufferAttribute?t[i]*e.data.stride+e.offset:t[i]*r;for(let e=0;e<r;e++)a[s++]=n[o++]}return new eh(a,r,i)}if(this.index===null)return Y(`BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed.`),this;let n=new e,r=this.index.array,i=this.attributes;for(let e in i){let a=i[e],o=t(a,r);n.setAttribute(e,o)}let a=this.morphAttributes;for(let e in a){let i=[],o=a[e];for(let e=0,n=o.length;e<n;e++){let n=o[e],a=t(n,r);i.push(a)}n.morphAttributes[e]=i}n.morphTargetsRelative=this.morphTargetsRelative;let o=this.groups;for(let e=0,t=o.length;e<t;e++){let t=o[e];n.addGroup(t.start,t.count,t.materialIndex)}return n}toJSON(){let e={metadata:{version:4.7,type:`BufferGeometry`,generator:`BufferGeometry.toJSON`}};if(e.uuid=this.uuid,e.type=this.parameters!==void 0&&this._transformed===!0?`BufferGeometry`:this.type,this.name!==``&&(e.name=this.name),Object.keys(this.userData).length>0&&(e.userData=this.userData),this.parameters!==void 0&&this._transformed!==!0){let t=this.parameters;for(let n in t)t[n]!==void 0&&(e[n]=t[n]);return e}e.data={attributes:{}};let t=this.index;t!==null&&(e.data.index={type:t.array.constructor.name,array:Array.prototype.slice.call(t.array)});let n=this.attributes;for(let t in n){let r=n[t];e.data.attributes[t]=r.toJSON(e.data)}let r={},i=!1;for(let t in this.morphAttributes){let n=this.morphAttributes[t],a=[];for(let t=0,r=n.length;t<r;t++){let r=n[t];a.push(r.toJSON(e.data))}a.length>0&&(r[t]=a,i=!0)}i&&(e.data.morphAttributes=r,e.data.morphTargetsRelative=this.morphTargetsRelative);let a=this.groups;a.length>0&&(e.data.groups=JSON.parse(JSON.stringify(a)));let o=this.boundingSphere;return o!==null&&(e.data.boundingSphere=o.toJSON()),e}clone(){return new this.constructor().copy(this)}copy(e){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;let t={};this.name=e.name;let n=e.index;n!==null&&this.setIndex(n.clone());let r=e.attributes;for(let e in r){let n=r[e];this.setAttribute(e,n.clone(t))}let i=e.morphAttributes;for(let e in i){let n=[],r=i[e];for(let e=0,i=r.length;e<i;e++)n.push(r[e].clone(t));this.morphAttributes[e]=n}this.morphTargetsRelative=e.morphTargetsRelative;let a=e.groups;for(let e=0,t=a.length;e<t;e++){let t=a[e];this.addGroup(t.start,t.count,t.materialIndex)}let o=e.boundingBox;o!==null&&(this.boundingBox=o.clone());let s=e.boundingSphere;return s!==null&&(this.boundingSphere=s.clone()),this.drawRange.start=e.drawRange.start,this.drawRange.count=e.drawRange.count,this.userData=e.userData,this._transformed=e._transformed,this}dispose(){this.dispatchEvent({type:`dispose`})}},gh=0,_h=class extends ip{constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:gh++}),this.uuid=cp(),this.name=``,this.type=`Material`,this.blending=1,this.side=0,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=204,this.blendDst=205,this.blendEquation=100,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new ym(0,0,0),this.blendAlpha=0,this.depthFunc=3,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=519,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=Wf,this.stencilZFail=Wf,this.stencilZPass=Wf,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.allowOverride=!0,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(e){this._alphaTest>0!=e>0&&this.version++,this._alphaTest=e}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(e){if(e!==void 0)for(let t in e){let n=e[t];if(n===void 0){Y(`Material: parameter '${t}' has value of undefined.`);continue}let r=this[t];if(r===void 0){Y(`Material: '${t}' is not a property of THREE.${this.type}.`);continue}r&&r.isColor?r.set(n):r&&r.isVector2&&n&&n.isVector2||r&&r.isEuler&&n&&n.isEuler||r&&r.isVector3&&n&&n.isVector3?r.copy(n):this[t]=n}}toJSON(e){let t=e===void 0||typeof e==`string`;t&&(e={textures:{},images:{}});let n={metadata:{version:4.7,type:`Material`,generator:`Material.toJSON`}};n.uuid=this.uuid,n.type=this.type,this.name!==``&&(n.name=this.name),this.color&&this.color.isColor&&(n.color=this.color.getHex()),this.roughness!==void 0&&(n.roughness=this.roughness),this.metalness!==void 0&&(n.metalness=this.metalness),this.sheen!==void 0&&(n.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(n.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(n.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(n.emissive=this.emissive.getHex()),this.emissiveIntensity!==void 0&&this.emissiveIntensity!==1&&(n.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(n.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(n.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(n.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(n.shininess=this.shininess),this.clearcoat!==void 0&&(n.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(n.clearcoatRoughness=this.clearcoatRoughness),this.clearcoatMap&&this.clearcoatMap.isTexture&&(n.clearcoatMap=this.clearcoatMap.toJSON(e).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(n.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(e).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(n.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(e).uuid,n.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.sheenColorMap&&this.sheenColorMap.isTexture&&(n.sheenColorMap=this.sheenColorMap.toJSON(e).uuid),this.sheenRoughnessMap&&this.sheenRoughnessMap.isTexture&&(n.sheenRoughnessMap=this.sheenRoughnessMap.toJSON(e).uuid),this.dispersion!==void 0&&(n.dispersion=this.dispersion),this.iridescence!==void 0&&(n.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(n.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessRange!==void 0&&(n.iridescenceThicknessRange=this.iridescenceThicknessRange),this.iridescenceMap&&this.iridescenceMap.isTexture&&(n.iridescenceMap=this.iridescenceMap.toJSON(e).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(n.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(e).uuid),this.anisotropy!==void 0&&(n.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(n.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(n.anisotropyMap=this.anisotropyMap.toJSON(e).uuid),this.map&&this.map.isTexture&&(n.map=this.map.toJSON(e).uuid),this.matcap&&this.matcap.isTexture&&(n.matcap=this.matcap.toJSON(e).uuid),this.alphaMap&&this.alphaMap.isTexture&&(n.alphaMap=this.alphaMap.toJSON(e).uuid),this.lightMap&&this.lightMap.isTexture&&(n.lightMap=this.lightMap.toJSON(e).uuid,n.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(n.aoMap=this.aoMap.toJSON(e).uuid,n.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(n.bumpMap=this.bumpMap.toJSON(e).uuid,n.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(n.normalMap=this.normalMap.toJSON(e).uuid,n.normalMapType=this.normalMapType,n.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(n.displacementMap=this.displacementMap.toJSON(e).uuid,n.displacementScale=this.displacementScale,n.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(n.roughnessMap=this.roughnessMap.toJSON(e).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(n.metalnessMap=this.metalnessMap.toJSON(e).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(n.emissiveMap=this.emissiveMap.toJSON(e).uuid),this.specularMap&&this.specularMap.isTexture&&(n.specularMap=this.specularMap.toJSON(e).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(n.specularIntensityMap=this.specularIntensityMap.toJSON(e).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(n.specularColorMap=this.specularColorMap.toJSON(e).uuid),this.envMap&&this.envMap.isTexture&&(n.envMap=this.envMap.toJSON(e).uuid,this.combine!==void 0&&(n.combine=this.combine)),this.envMapRotation!==void 0&&(n.envMapRotation=this.envMapRotation.toArray()),this.envMapIntensity!==void 0&&(n.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(n.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(n.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(n.gradientMap=this.gradientMap.toJSON(e).uuid),this.transmission!==void 0&&(n.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(n.transmissionMap=this.transmissionMap.toJSON(e).uuid),this.thickness!==void 0&&(n.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(n.thicknessMap=this.thicknessMap.toJSON(e).uuid),this.attenuationDistance!==void 0&&this.attenuationDistance!==1/0&&(n.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(n.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(n.size=this.size),this.shadowSide!==null&&(n.shadowSide=this.shadowSide),this.sizeAttenuation!==void 0&&(n.sizeAttenuation=this.sizeAttenuation),this.blending!==1&&(n.blending=this.blending),this.side!==0&&(n.side=this.side),this.vertexColors===!0&&(n.vertexColors=!0),this.opacity<1&&(n.opacity=this.opacity),this.transparent===!0&&(n.transparent=!0),this.blendSrc!==204&&(n.blendSrc=this.blendSrc),this.blendDst!==205&&(n.blendDst=this.blendDst),this.blendEquation!==100&&(n.blendEquation=this.blendEquation),this.blendSrcAlpha!==null&&(n.blendSrcAlpha=this.blendSrcAlpha),this.blendDstAlpha!==null&&(n.blendDstAlpha=this.blendDstAlpha),this.blendEquationAlpha!==null&&(n.blendEquationAlpha=this.blendEquationAlpha),this.blendColor&&this.blendColor.isColor&&(n.blendColor=this.blendColor.getHex()),this.blendAlpha!==0&&(n.blendAlpha=this.blendAlpha),this.depthFunc!==3&&(n.depthFunc=this.depthFunc),this.depthTest===!1&&(n.depthTest=this.depthTest),this.depthWrite===!1&&(n.depthWrite=this.depthWrite),this.colorWrite===!1&&(n.colorWrite=this.colorWrite),this.stencilWriteMask!==255&&(n.stencilWriteMask=this.stencilWriteMask),this.stencilFunc!==519&&(n.stencilFunc=this.stencilFunc),this.stencilRef!==0&&(n.stencilRef=this.stencilRef),this.stencilFuncMask!==255&&(n.stencilFuncMask=this.stencilFuncMask),this.stencilFail!==7680&&(n.stencilFail=this.stencilFail),this.stencilZFail!==7680&&(n.stencilZFail=this.stencilZFail),this.stencilZPass!==7680&&(n.stencilZPass=this.stencilZPass),this.stencilWrite===!0&&(n.stencilWrite=this.stencilWrite),this.rotation!==void 0&&this.rotation!==0&&(n.rotation=this.rotation),this.polygonOffset===!0&&(n.polygonOffset=!0),this.polygonOffsetFactor!==0&&(n.polygonOffsetFactor=this.polygonOffsetFactor),this.polygonOffsetUnits!==0&&(n.polygonOffsetUnits=this.polygonOffsetUnits),this.linewidth!==void 0&&this.linewidth!==1&&(n.linewidth=this.linewidth),this.dashSize!==void 0&&(n.dashSize=this.dashSize),this.gapSize!==void 0&&(n.gapSize=this.gapSize),this.scale!==void 0&&(n.scale=this.scale),this.dithering===!0&&(n.dithering=!0),this.alphaTest>0&&(n.alphaTest=this.alphaTest),this.alphaHash===!0&&(n.alphaHash=!0),this.alphaToCoverage===!0&&(n.alphaToCoverage=!0),this.premultipliedAlpha===!0&&(n.premultipliedAlpha=!0),this.forceSinglePass===!0&&(n.forceSinglePass=!0),this.allowOverride===!1&&(n.allowOverride=!1),this.wireframe===!0&&(n.wireframe=!0),this.wireframeLinewidth>1&&(n.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!==`round`&&(n.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!==`round`&&(n.wireframeLinejoin=this.wireframeLinejoin),this.flatShading===!0&&(n.flatShading=!0),this.visible===!1&&(n.visible=!1),this.toneMapped===!1&&(n.toneMapped=!1),this.fog===!1&&(n.fog=!1),Object.keys(this.userData).length>0&&(n.userData=this.userData);function r(e){let t=[];for(let n in e){let r=e[n];delete r.metadata,t.push(r)}return t}if(t){let t=r(e.textures),i=r(e.images);t.length>0&&(n.textures=t),i.length>0&&(n.images=i)}return n}fromJSON(e,t){if(e.uuid!==void 0&&(this.uuid=e.uuid),e.name!==void 0&&(this.name=e.name),e.color!==void 0&&this.color!==void 0&&this.color.setHex(e.color),e.roughness!==void 0&&(this.roughness=e.roughness),e.metalness!==void 0&&(this.metalness=e.metalness),e.sheen!==void 0&&(this.sheen=e.sheen),e.sheenColor!==void 0&&(this.sheenColor=new ym().setHex(e.sheenColor)),e.sheenRoughness!==void 0&&(this.sheenRoughness=e.sheenRoughness),e.emissive!==void 0&&this.emissive!==void 0&&this.emissive.setHex(e.emissive),e.specular!==void 0&&this.specular!==void 0&&this.specular.setHex(e.specular),e.specularIntensity!==void 0&&(this.specularIntensity=e.specularIntensity),e.specularColor!==void 0&&this.specularColor!==void 0&&this.specularColor.setHex(e.specularColor),e.shininess!==void 0&&(this.shininess=e.shininess),e.clearcoat!==void 0&&(this.clearcoat=e.clearcoat),e.clearcoatRoughness!==void 0&&(this.clearcoatRoughness=e.clearcoatRoughness),e.dispersion!==void 0&&(this.dispersion=e.dispersion),e.iridescence!==void 0&&(this.iridescence=e.iridescence),e.iridescenceIOR!==void 0&&(this.iridescenceIOR=e.iridescenceIOR),e.iridescenceThicknessRange!==void 0&&(this.iridescenceThicknessRange=e.iridescenceThicknessRange),e.transmission!==void 0&&(this.transmission=e.transmission),e.thickness!==void 0&&(this.thickness=e.thickness),e.attenuationDistance!==void 0&&(this.attenuationDistance=e.attenuationDistance),e.attenuationColor!==void 0&&this.attenuationColor!==void 0&&this.attenuationColor.setHex(e.attenuationColor),e.anisotropy!==void 0&&(this.anisotropy=e.anisotropy),e.anisotropyRotation!==void 0&&(this.anisotropyRotation=e.anisotropyRotation),e.fog!==void 0&&(this.fog=e.fog),e.flatShading!==void 0&&(this.flatShading=e.flatShading),e.blending!==void 0&&(this.blending=e.blending),e.combine!==void 0&&(this.combine=e.combine),e.side!==void 0&&(this.side=e.side),e.shadowSide!==void 0&&(this.shadowSide=e.shadowSide),e.opacity!==void 0&&(this.opacity=e.opacity),e.transparent!==void 0&&(this.transparent=e.transparent),e.alphaTest!==void 0&&(this.alphaTest=e.alphaTest),e.alphaHash!==void 0&&(this.alphaHash=e.alphaHash),e.depthFunc!==void 0&&(this.depthFunc=e.depthFunc),e.depthTest!==void 0&&(this.depthTest=e.depthTest),e.depthWrite!==void 0&&(this.depthWrite=e.depthWrite),e.colorWrite!==void 0&&(this.colorWrite=e.colorWrite),e.blendSrc!==void 0&&(this.blendSrc=e.blendSrc),e.blendDst!==void 0&&(this.blendDst=e.blendDst),e.blendEquation!==void 0&&(this.blendEquation=e.blendEquation),e.blendSrcAlpha!==void 0&&(this.blendSrcAlpha=e.blendSrcAlpha),e.blendDstAlpha!==void 0&&(this.blendDstAlpha=e.blendDstAlpha),e.blendEquationAlpha!==void 0&&(this.blendEquationAlpha=e.blendEquationAlpha),e.blendColor!==void 0&&this.blendColor!==void 0&&this.blendColor.setHex(e.blendColor),e.blendAlpha!==void 0&&(this.blendAlpha=e.blendAlpha),e.stencilWriteMask!==void 0&&(this.stencilWriteMask=e.stencilWriteMask),e.stencilFunc!==void 0&&(this.stencilFunc=e.stencilFunc),e.stencilRef!==void 0&&(this.stencilRef=e.stencilRef),e.stencilFuncMask!==void 0&&(this.stencilFuncMask=e.stencilFuncMask),e.stencilFail!==void 0&&(this.stencilFail=e.stencilFail),e.stencilZFail!==void 0&&(this.stencilZFail=e.stencilZFail),e.stencilZPass!==void 0&&(this.stencilZPass=e.stencilZPass),e.stencilWrite!==void 0&&(this.stencilWrite=e.stencilWrite),e.wireframe!==void 0&&(this.wireframe=e.wireframe),e.wireframeLinewidth!==void 0&&(this.wireframeLinewidth=e.wireframeLinewidth),e.wireframeLinecap!==void 0&&(this.wireframeLinecap=e.wireframeLinecap),e.wireframeLinejoin!==void 0&&(this.wireframeLinejoin=e.wireframeLinejoin),e.rotation!==void 0&&(this.rotation=e.rotation),e.linewidth!==void 0&&(this.linewidth=e.linewidth),e.dashSize!==void 0&&(this.dashSize=e.dashSize),e.gapSize!==void 0&&(this.gapSize=e.gapSize),e.scale!==void 0&&(this.scale=e.scale),e.polygonOffset!==void 0&&(this.polygonOffset=e.polygonOffset),e.polygonOffsetFactor!==void 0&&(this.polygonOffsetFactor=e.polygonOffsetFactor),e.polygonOffsetUnits!==void 0&&(this.polygonOffsetUnits=e.polygonOffsetUnits),e.dithering!==void 0&&(this.dithering=e.dithering),e.alphaToCoverage!==void 0&&(this.alphaToCoverage=e.alphaToCoverage),e.premultipliedAlpha!==void 0&&(this.premultipliedAlpha=e.premultipliedAlpha),e.forceSinglePass!==void 0&&(this.forceSinglePass=e.forceSinglePass),e.allowOverride!==void 0&&(this.allowOverride=e.allowOverride),e.visible!==void 0&&(this.visible=e.visible),e.toneMapped!==void 0&&(this.toneMapped=e.toneMapped),e.userData!==void 0&&(this.userData=e.userData),e.vertexColors!==void 0&&(typeof e.vertexColors==`number`?this.vertexColors=e.vertexColors>0:this.vertexColors=e.vertexColors),e.size!==void 0&&(this.size=e.size),e.sizeAttenuation!==void 0&&(this.sizeAttenuation=e.sizeAttenuation),e.map!==void 0&&(this.map=t[e.map]||null),e.matcap!==void 0&&(this.matcap=t[e.matcap]||null),e.alphaMap!==void 0&&(this.alphaMap=t[e.alphaMap]||null),e.bumpMap!==void 0&&(this.bumpMap=t[e.bumpMap]||null),e.bumpScale!==void 0&&(this.bumpScale=e.bumpScale),e.normalMap!==void 0&&(this.normalMap=t[e.normalMap]||null),e.normalMapType!==void 0&&(this.normalMapType=e.normalMapType),e.normalScale!==void 0){let t=e.normalScale;Array.isArray(t)===!1&&(t=[t,t]),this.normalScale=new mp().fromArray(t)}return e.displacementMap!==void 0&&(this.displacementMap=t[e.displacementMap]||null),e.displacementScale!==void 0&&(this.displacementScale=e.displacementScale),e.displacementBias!==void 0&&(this.displacementBias=e.displacementBias),e.roughnessMap!==void 0&&(this.roughnessMap=t[e.roughnessMap]||null),e.metalnessMap!==void 0&&(this.metalnessMap=t[e.metalnessMap]||null),e.emissiveMap!==void 0&&(this.emissiveMap=t[e.emissiveMap]||null),e.emissiveIntensity!==void 0&&(this.emissiveIntensity=e.emissiveIntensity),e.specularMap!==void 0&&(this.specularMap=t[e.specularMap]||null),e.specularIntensityMap!==void 0&&(this.specularIntensityMap=t[e.specularIntensityMap]||null),e.specularColorMap!==void 0&&(this.specularColorMap=t[e.specularColorMap]||null),e.envMap!==void 0&&(this.envMap=t[e.envMap]||null),e.envMapRotation!==void 0&&this.envMapRotation.fromArray(e.envMapRotation),e.envMapIntensity!==void 0&&(this.envMapIntensity=e.envMapIntensity),e.reflectivity!==void 0&&(this.reflectivity=e.reflectivity),e.refractionRatio!==void 0&&(this.refractionRatio=e.refractionRatio),e.lightMap!==void 0&&(this.lightMap=t[e.lightMap]||null),e.lightMapIntensity!==void 0&&(this.lightMapIntensity=e.lightMapIntensity),e.aoMap!==void 0&&(this.aoMap=t[e.aoMap]||null),e.aoMapIntensity!==void 0&&(this.aoMapIntensity=e.aoMapIntensity),e.gradientMap!==void 0&&(this.gradientMap=t[e.gradientMap]||null),e.clearcoatMap!==void 0&&(this.clearcoatMap=t[e.clearcoatMap]||null),e.clearcoatRoughnessMap!==void 0&&(this.clearcoatRoughnessMap=t[e.clearcoatRoughnessMap]||null),e.clearcoatNormalMap!==void 0&&(this.clearcoatNormalMap=t[e.clearcoatNormalMap]||null),e.clearcoatNormalScale!==void 0&&(this.clearcoatNormalScale=new mp().fromArray(e.clearcoatNormalScale)),e.iridescenceMap!==void 0&&(this.iridescenceMap=t[e.iridescenceMap]||null),e.iridescenceThicknessMap!==void 0&&(this.iridescenceThicknessMap=t[e.iridescenceThicknessMap]||null),e.transmissionMap!==void 0&&(this.transmissionMap=t[e.transmissionMap]||null),e.thicknessMap!==void 0&&(this.thicknessMap=t[e.thicknessMap]||null),e.anisotropyMap!==void 0&&(this.anisotropyMap=t[e.anisotropyMap]||null),e.sheenColorMap!==void 0&&(this.sheenColorMap=t[e.sheenColorMap]||null),e.sheenRoughnessMap!==void 0&&(this.sheenRoughnessMap=t[e.sheenRoughnessMap]||null),this}clone(){return new this.constructor().copy(this)}copy(e){this.name=e.name,this.blending=e.blending,this.side=e.side,this.vertexColors=e.vertexColors,this.opacity=e.opacity,this.transparent=e.transparent,this.blendSrc=e.blendSrc,this.blendDst=e.blendDst,this.blendEquation=e.blendEquation,this.blendSrcAlpha=e.blendSrcAlpha,this.blendDstAlpha=e.blendDstAlpha,this.blendEquationAlpha=e.blendEquationAlpha,this.blendColor.copy(e.blendColor),this.blendAlpha=e.blendAlpha,this.depthFunc=e.depthFunc,this.depthTest=e.depthTest,this.depthWrite=e.depthWrite,this.stencilWriteMask=e.stencilWriteMask,this.stencilFunc=e.stencilFunc,this.stencilRef=e.stencilRef,this.stencilFuncMask=e.stencilFuncMask,this.stencilFail=e.stencilFail,this.stencilZFail=e.stencilZFail,this.stencilZPass=e.stencilZPass,this.stencilWrite=e.stencilWrite;let t=e.clippingPlanes,n=null;if(t!==null){let e=t.length;n=Array(e);for(let r=0;r!==e;++r)n[r]=t[r].clone()}return this.clippingPlanes=n,this.clipIntersection=e.clipIntersection,this.clipShadows=e.clipShadows,this.shadowSide=e.shadowSide,this.colorWrite=e.colorWrite,this.precision=e.precision,this.polygonOffset=e.polygonOffset,this.polygonOffsetFactor=e.polygonOffsetFactor,this.polygonOffsetUnits=e.polygonOffsetUnits,this.dithering=e.dithering,this.alphaTest=e.alphaTest,this.alphaHash=e.alphaHash,this.alphaToCoverage=e.alphaToCoverage,this.premultipliedAlpha=e.premultipliedAlpha,this.forceSinglePass=e.forceSinglePass,this.allowOverride=e.allowOverride,this.visible=e.visible,this.toneMapped=e.toneMapped,this.userData=JSON.parse(JSON.stringify(e.userData)),this}dispose(){this.dispatchEvent({type:`dispose`})}set needsUpdate(e){e===!0&&this.version++}},vh=new Z,yh=new Z,bh=new Z,xh=new Z,Sh=new Z,Ch=new Z,wh=new Z,Th=class{constructor(e=new Z,t=new Z(0,0,-1)){this.origin=e,this.direction=t}set(e,t){return this.origin.copy(e),this.direction.copy(t),this}copy(e){return this.origin.copy(e.origin),this.direction.copy(e.direction),this}at(e,t){return t.copy(this.origin).addScaledVector(this.direction,e)}lookAt(e){return this.direction.copy(e).sub(this.origin).normalize(),this}recast(e){return this.origin.copy(this.at(e,vh)),this}closestPointToPoint(e,t){t.subVectors(e,this.origin);let n=t.dot(this.direction);return n<0?t.copy(this.origin):t.copy(this.origin).addScaledVector(this.direction,n)}distanceToPoint(e){return Math.sqrt(this.distanceSqToPoint(e))}distanceSqToPoint(e){let t=vh.subVectors(e,this.origin).dot(this.direction);return t<0?this.origin.distanceToSquared(e):(vh.copy(this.origin).addScaledVector(this.direction,t),vh.distanceToSquared(e))}distanceSqToSegment(e,t,n,r){yh.copy(e).add(t).multiplyScalar(.5),bh.copy(t).sub(e).normalize(),xh.copy(this.origin).sub(yh);let i=e.distanceTo(t)*.5,a=-this.direction.dot(bh),o=xh.dot(this.direction),s=-xh.dot(bh),c=xh.lengthSq(),l=Math.abs(1-a*a),u,d,f,p;if(l>0)if(u=a*s-o,d=a*o-s,p=i*l,u>=0)if(d>=-p)if(d<=p){let e=1/l;u*=e,d*=e,f=u*(u+a*d+2*o)+d*(a*u+d+2*s)+c}else d=i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;else d=-i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;else d<=-p?(u=Math.max(0,-(-a*i+o)),d=u>0?-i:Math.min(Math.max(-i,-s),i),f=-u*u+d*(d+2*s)+c):d<=p?(u=0,d=Math.min(Math.max(-i,-s),i),f=d*(d+2*s)+c):(u=Math.max(0,-(a*i+o)),d=u>0?i:Math.min(Math.max(-i,-s),i),f=-u*u+d*(d+2*s)+c);else d=a>0?-i:i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;return n&&n.copy(this.origin).addScaledVector(this.direction,u),r&&r.copy(yh).addScaledVector(bh,d),f}intersectSphere(e,t){vh.subVectors(e.center,this.origin);let n=vh.dot(this.direction),r=vh.dot(vh)-n*n,i=e.radius*e.radius;if(r>i)return null;let a=Math.sqrt(i-r),o=n-a,s=n+a;return s<0?null:o<0?this.at(s,t):this.at(o,t)}intersectsSphere(e){return e.radius<0?!1:this.distanceSqToPoint(e.center)<=e.radius*e.radius}distanceToPlane(e){let t=e.normal.dot(this.direction);if(t===0)return e.distanceToPoint(this.origin)===0?0:null;let n=-(this.origin.dot(e.normal)+e.constant)/t;return n>=0?n:null}intersectPlane(e,t){let n=this.distanceToPlane(e);return n===null?null:this.at(n,t)}intersectsPlane(e){let t=e.distanceToPoint(this.origin);return t===0||e.normal.dot(this.direction)*t<0}intersectBox(e,t){let n,r,i,a,o,s,c=1/this.direction.x,l=1/this.direction.y,u=1/this.direction.z,d=this.origin;return c>=0?(n=(e.min.x-d.x)*c,r=(e.max.x-d.x)*c):(n=(e.max.x-d.x)*c,r=(e.min.x-d.x)*c),l>=0?(i=(e.min.y-d.y)*l,a=(e.max.y-d.y)*l):(i=(e.max.y-d.y)*l,a=(e.min.y-d.y)*l),n>a||i>r||((i>n||isNaN(n))&&(n=i),(a<r||isNaN(r))&&(r=a),u>=0?(o=(e.min.z-d.z)*u,s=(e.max.z-d.z)*u):(o=(e.max.z-d.z)*u,s=(e.min.z-d.z)*u),n>s||o>r)||((o>n||n!==n)&&(n=o),(s<r||r!==r)&&(r=s),r<0)?null:this.at(n>=0?n:r,t)}intersectsBox(e){return this.intersectBox(e,vh)!==null}intersectTriangle(e,t,n,r,i){Sh.subVectors(t,e),Ch.subVectors(n,e),wh.crossVectors(Sh,Ch);let a=this.direction.dot(wh),o;if(a>0){if(r)return null;o=1}else if(a<0)o=-1,a=-a;else return null;xh.subVectors(this.origin,e);let s=o*this.direction.dot(Ch.crossVectors(xh,Ch));if(s<0)return null;let c=o*this.direction.dot(Sh.cross(xh));if(c<0||s+c>a)return null;let l=-o*xh.dot(wh);return l<0?null:this.at(l/a,i)}applyMatrix4(e){return this.origin.applyMatrix4(e),this.direction.transformDirection(e),this}equals(e){return e.origin.equals(this.origin)&&e.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}},Eh=class extends _h{constructor(e){super(),this.isMeshBasicMaterial=!0,this.type=`MeshBasicMaterial`,this.color=new ym(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Jp,this.combine=0,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap=`round`,this.wireframeLinejoin=`round`,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.specularMap=e.specularMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.combine=e.combine,this.reflectivity=e.reflectivity,this.refractionRatio=e.refractionRatio,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.fog=e.fog,this}},Dh=new Rp,Oh=new Th,kh=new sh,Ah=new Z,jh=new Z,Mh=new Z,Nh=new Z,Ph=new Z,Fh=new Z,Ih=new Z,Lh=new Z,Rh=class extends dm{constructor(e=new hh,t=new Eh){super(),this.isMesh=!0,this.type=`Mesh`,this.geometry=e,this.material=t,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.count=1,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),e.morphTargetInfluences!==void 0&&(this.morphTargetInfluences=e.morphTargetInfluences.slice()),e.morphTargetDictionary!==void 0&&(this.morphTargetDictionary=Object.assign({},e.morphTargetDictionary)),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}updateMorphTargets(){let e=this.geometry.morphAttributes,t=Object.keys(e);if(t.length>0){let n=e[t[0]];if(n!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let e=0,t=n.length;e<t;e++){let t=n[e].name||String(e);this.morphTargetInfluences.push(0),this.morphTargetDictionary[t]=e}}}}getVertexPosition(e,t){let n=this.geometry,r=n.attributes.position,i=n.morphAttributes.position,a=n.morphTargetsRelative;t.fromBufferAttribute(r,e);let o=this.morphTargetInfluences;if(i&&o){Fh.set(0,0,0);for(let n=0,r=i.length;n<r;n++){let r=o[n],s=i[n];r!==0&&(Ph.fromBufferAttribute(s,e),a?Fh.addScaledVector(Ph,r):Fh.addScaledVector(Ph.sub(t),r))}t.add(Fh)}return t}raycast(e,t){let n=this.geometry,r=this.material,i=this.matrixWorld;r!==void 0&&(n.boundingSphere===null&&n.computeBoundingSphere(),kh.copy(n.boundingSphere),kh.applyMatrix4(i),Oh.copy(e.ray).recast(e.near),!(kh.containsPoint(Oh.origin)===!1&&(Oh.intersectSphere(kh,Ah)===null||Oh.origin.distanceToSquared(Ah)>(e.far-e.near)**2))&&(Dh.copy(i).invert(),Oh.copy(e.ray).applyMatrix4(Dh),!(n.boundingBox!==null&&Oh.intersectsBox(n.boundingBox)===!1)&&this._computeIntersections(e,t,Oh)))}_computeIntersections(e,t,n){let r,i=this.geometry,a=this.material,o=i.index,s=i.attributes.position,c=i.attributes.uv,l=i.attributes.uv1,u=i.attributes.normal,d=i.groups,f=i.drawRange;if(o!==null)if(Array.isArray(a))for(let i=0,s=d.length;i<s;i++){let s=d[i],p=a[s.materialIndex],m=Math.max(s.start,f.start),h=Math.min(o.count,Math.min(s.start+s.count,f.start+f.count));for(let i=m,a=h;i<a;i+=3){let a=o.getX(i),d=o.getX(i+1),f=o.getX(i+2);r=Bh(this,p,e,n,c,l,u,a,d,f),r&&(r.faceIndex=Math.floor(i/3),r.face.materialIndex=s.materialIndex,t.push(r))}}else{let i=Math.max(0,f.start),s=Math.min(o.count,f.start+f.count);for(let d=i,f=s;d<f;d+=3){let i=o.getX(d),s=o.getX(d+1),f=o.getX(d+2);r=Bh(this,a,e,n,c,l,u,i,s,f),r&&(r.faceIndex=Math.floor(d/3),t.push(r))}}else if(s!==void 0)if(Array.isArray(a))for(let i=0,o=d.length;i<o;i++){let o=d[i],p=a[o.materialIndex],m=Math.max(o.start,f.start),h=Math.min(s.count,Math.min(o.start+o.count,f.start+f.count));for(let i=m,a=h;i<a;i+=3){let a=i,s=i+1,d=i+2;r=Bh(this,p,e,n,c,l,u,a,s,d),r&&(r.faceIndex=Math.floor(i/3),r.face.materialIndex=o.materialIndex,t.push(r))}}else{let i=Math.max(0,f.start),o=Math.min(s.count,f.start+f.count);for(let s=i,d=o;s<d;s+=3){let i=s,o=s+1,d=s+2;r=Bh(this,a,e,n,c,l,u,i,o,d),r&&(r.faceIndex=Math.floor(s/3),t.push(r))}}}};function zh(e,t,n,r,i,a,o,s){let c;if(c=t.side===1?r.intersectTriangle(o,a,i,!0,s):r.intersectTriangle(i,a,o,t.side===0,s),c===null)return null;Lh.copy(s),Lh.applyMatrix4(e.matrixWorld);let l=n.ray.origin.distanceTo(Lh);return l<n.near||l>n.far?null:{distance:l,point:Lh.clone(),object:e}}function Bh(e,t,n,r,i,a,o,s,c,l){e.getVertexPosition(s,jh),e.getVertexPosition(c,Mh),e.getVertexPosition(l,Nh);let u=zh(e,t,n,r,jh,Mh,Nh,Ih);if(u){let e=new Z;Fm.getBarycoord(Ih,jh,Mh,Nh,e),i&&(u.uv=Fm.getInterpolatedAttribute(i,s,c,l,e,new mp)),a&&(u.uv1=Fm.getInterpolatedAttribute(a,s,c,l,e,new mp)),o&&(u.normal=Fm.getInterpolatedAttribute(o,s,c,l,e,new Z),u.normal.dot(r.direction)>0&&u.normal.multiplyScalar(-1));let t={a:s,b:c,c:l,normal:new Z,materialIndex:0};Fm.getNormal(jh,Mh,Nh,t.normal),u.face=t,u.barycoord=e}return u}var Vh=class extends Mp{constructor(e=null,t=1,n=1,r,i,a,o,s,c=bd,l=bd,u,d){super(null,a,o,s,c,l,r,i,u,d),this.isDataTexture=!0,this.image={data:e,width:t,height:n},this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}},Hh=new Z,Uh=new Z,Wh=new Q,Gh=class{constructor(e=new Z(1,0,0),t=0){this.isPlane=!0,this.normal=e,this.constant=t}set(e,t){return this.normal.copy(e),this.constant=t,this}setComponents(e,t,n,r){return this.normal.set(e,t,n),this.constant=r,this}setFromNormalAndCoplanarPoint(e,t){return this.normal.copy(e),this.constant=-t.dot(this.normal),this}setFromCoplanarPoints(e,t,n){let r=Hh.subVectors(n,t).cross(Uh.subVectors(e,t)).normalize();return this.setFromNormalAndCoplanarPoint(r,e),this}copy(e){return this.normal.copy(e.normal),this.constant=e.constant,this}normalize(){let e=1/this.normal.length();return this.normal.multiplyScalar(e),this.constant*=e,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(e){return this.normal.dot(e)+this.constant}distanceToSphere(e){return this.distanceToPoint(e.center)-e.radius}projectPoint(e,t){return t.copy(e).addScaledVector(this.normal,-this.distanceToPoint(e))}intersectLine(e,t,n=!0){let r=e.delta(Hh),i=this.normal.dot(r);if(i===0)return this.distanceToPoint(e.start)===0?t.copy(e.start):null;let a=-(e.start.dot(this.normal)+this.constant)/i;return n===!0&&(a<0||a>1)?null:t.copy(e.start).addScaledVector(r,a)}intersectsLine(e){let t=this.distanceToPoint(e.start),n=this.distanceToPoint(e.end);return t<0&&n>0||n<0&&t>0}intersectsBox(e){return e.intersectsPlane(this)}intersectsSphere(e){return e.intersectsPlane(this)}coplanarPoint(e){return e.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(e,t){let n=t||Wh.getNormalMatrix(e),r=this.coplanarPoint(Hh).applyMatrix4(e),i=this.normal.applyMatrix3(n).normalize();return this.constant=-r.dot(i),this}translate(e){return this.constant-=e.dot(this.normal),this}equals(e){return e.normal.equals(this.normal)&&e.constant===this.constant}clone(){return new this.constructor().copy(this)}},Kh=new sh,qh=new mp(.5,.5),Jh=new Z,Yh=class{constructor(e=new Gh,t=new Gh,n=new Gh,r=new Gh,i=new Gh,a=new Gh){this.planes=[e,t,n,r,i,a]}set(e,t,n,r,i,a){let o=this.planes;return o[0].copy(e),o[1].copy(t),o[2].copy(n),o[3].copy(r),o[4].copy(i),o[5].copy(a),this}copy(e){let t=this.planes;for(let n=0;n<6;n++)t[n].copy(e.planes[n]);return this}setFromProjectionMatrix(e,t=Kf,n=!1){let r=this.planes,i=e.elements,a=i[0],o=i[1],s=i[2],c=i[3],l=i[4],u=i[5],d=i[6],f=i[7],p=i[8],m=i[9],h=i[10],g=i[11],_=i[12],v=i[13],y=i[14],b=i[15];if(r[0].setComponents(c-a,f-l,g-p,b-_).normalize(),r[1].setComponents(c+a,f+l,g+p,b+_).normalize(),r[2].setComponents(c+o,f+u,g+m,b+v).normalize(),r[3].setComponents(c-o,f-u,g-m,b-v).normalize(),n)r[4].setComponents(s,d,h,y).normalize(),r[5].setComponents(c-s,f-d,g-h,b-y).normalize();else if(r[4].setComponents(c-s,f-d,g-h,b-y).normalize(),t===2e3)r[5].setComponents(c+s,f+d,g+h,b+y).normalize();else if(t===2001)r[5].setComponents(s,d,h,y).normalize();else throw Error(`THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: `+t);return this}intersectsObject(e){if(e.boundingSphere!==void 0)e.boundingSphere===null&&e.computeBoundingSphere(),Kh.copy(e.boundingSphere).applyMatrix4(e.matrixWorld);else{let t=e.geometry;t.boundingSphere===null&&t.computeBoundingSphere(),Kh.copy(t.boundingSphere).applyMatrix4(e.matrixWorld)}return this.intersectsSphere(Kh)}intersectsSprite(e){return Kh.center.set(0,0,0),Kh.radius=.7071067811865476+qh.distanceTo(e.center),Kh.applyMatrix4(e.matrixWorld),this.intersectsSphere(Kh)}intersectsSphere(e){let t=this.planes,n=e.center,r=-e.radius;for(let e=0;e<6;e++)if(t[e].distanceToPoint(n)<r)return!1;return!0}intersectsBox(e){let t=this.planes;for(let n=0;n<6;n++){let r=t[n];if(Jh.x=r.normal.x>0?e.max.x:e.min.x,Jh.y=r.normal.y>0?e.max.y:e.min.y,Jh.z=r.normal.z>0?e.max.z:e.min.z,r.distanceToPoint(Jh)<0)return!1}return!0}containsPoint(e){let t=this.planes;for(let n=0;n<6;n++)if(t[n].distanceToPoint(e)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}},Xh=class extends _h{constructor(e){super(),this.isLineBasicMaterial=!0,this.type=`LineBasicMaterial`,this.color=new ym(16777215),this.map=null,this.linewidth=1,this.linecap=`round`,this.linejoin=`round`,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.linewidth=e.linewidth,this.linecap=e.linecap,this.linejoin=e.linejoin,this.fog=e.fog,this}},Zh=new Z,Qh=new Z,$h=new Rp,eg=new Th,tg=new sh,ng=new Z,rg=new Z,ig=class extends dm{constructor(e=new hh,t=new Xh){super(),this.isLine=!0,this.type=`Line`,this.geometry=e,this.material=t,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}computeLineDistances(){let e=this.geometry;if(e.index===null){let t=e.attributes.position,n=[0];for(let e=1,r=t.count;e<r;e++)Zh.fromBufferAttribute(t,e-1),Qh.fromBufferAttribute(t,e),n[e]=n[e-1],n[e]+=Zh.distanceTo(Qh);e.setAttribute(`lineDistance`,new rh(n,1))}else Y(`Line.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.`);return this}raycast(e,t){let n=this.geometry,r=this.matrixWorld,i=e.params.Line.threshold,a=n.drawRange;if(n.boundingSphere===null&&n.computeBoundingSphere(),tg.copy(n.boundingSphere),tg.applyMatrix4(r),tg.radius+=i,e.ray.intersectsSphere(tg)===!1)return;$h.copy(r).invert(),eg.copy(e.ray).applyMatrix4($h);let o=i/((this.scale.x+this.scale.y+this.scale.z)/3),s=o*o,c=this.isLineSegments?2:1,l=n.index,u=n.attributes.position;if(l!==null){let n=Math.max(0,a.start),r=Math.min(l.count,a.start+a.count);for(let i=n,a=r-1;i<a;i+=c){let n=l.getX(i),r=l.getX(i+1),a=ag(this,e,eg,s,n,r,i);a&&t.push(a)}if(this.isLineLoop){let i=l.getX(r-1),a=l.getX(n),o=ag(this,e,eg,s,i,a,r-1);o&&t.push(o)}}else{let n=Math.max(0,a.start),r=Math.min(u.count,a.start+a.count);for(let i=n,a=r-1;i<a;i+=c){let n=ag(this,e,eg,s,i,i+1,i);n&&t.push(n)}if(this.isLineLoop){let i=ag(this,e,eg,s,r-1,n,r-1);i&&t.push(i)}}}updateMorphTargets(){let e=this.geometry.morphAttributes,t=Object.keys(e);if(t.length>0){let n=e[t[0]];if(n!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let e=0,t=n.length;e<t;e++){let t=n[e].name||String(e);this.morphTargetInfluences.push(0),this.morphTargetDictionary[t]=e}}}}};function ag(e,t,n,r,i,a,o){let s=e.geometry.attributes.position;if(Zh.fromBufferAttribute(s,i),Qh.fromBufferAttribute(s,a),n.distanceSqToSegment(Zh,Qh,ng,rg)>r)return;ng.applyMatrix4(e.matrixWorld);let c=t.ray.origin.distanceTo(ng);if(!(c<t.near||c>t.far))return{distance:c,point:rg.clone().applyMatrix4(e.matrixWorld),index:o,face:null,faceIndex:null,barycoord:null,object:e}}var og=new Z,sg=new Z,cg=class extends ig{constructor(e,t){super(e,t),this.isLineSegments=!0,this.type=`LineSegments`}computeLineDistances(){let e=this.geometry;if(e.index===null){let t=e.attributes.position,n=[];for(let e=0,r=t.count;e<r;e+=2)og.fromBufferAttribute(t,e),sg.fromBufferAttribute(t,e+1),n[e]=e===0?0:n[e-1],n[e+1]=n[e]+og.distanceTo(sg);e.setAttribute(`lineDistance`,new rh(n,1))}else Y(`LineSegments.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.`);return this}},lg=class extends Mp{constructor(e=[],t=301,n,r,i,a,o,s,c,l){super(e,t,n,r,i,a,o,s,c,l),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(e){this.image=e}},ug=class extends Mp{constructor(e,t,n=jd,r,i,a,o=bd,s=bd,c,l=Hd,u=1){if(l!==1026&&l!==1027)throw Error(`THREE.DepthTexture: format must be either THREE.DepthFormat or THREE.DepthStencilFormat`);super({width:e,height:t,depth:u},r,i,a,o,s,l,n,c),this.isDepthTexture=!0,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(e){return super.copy(e),this.source=new Op(Object.assign({},e.image)),this.compareFunction=e.compareFunction,this}toJSON(e){let t=super.toJSON(e);return this.compareFunction!==null&&(t.compareFunction=this.compareFunction),t}},dg=class extends ug{constructor(e,t=jd,n=301,r,i,a=bd,o=bd,s,c=Hd){let l={width:e,height:e,depth:1},u=[l,l,l,l,l,l];super(e,e,t,n,r,i,a,o,s,c),this.image=u,this.isCubeDepthTexture=!0,this.isCubeTexture=!0}get images(){return this.image}set images(e){this.image=e}},fg=class extends Mp{constructor(e=null){super(),this.sourceTexture=e,this.isExternalTexture=!0}copy(e){return super.copy(e),this.sourceTexture=e.sourceTexture,this}},pg=class e extends hh{constructor(e=1,t=1,n=1,r=1,i=1,a=1){super(),this.type=`BoxGeometry`,this.parameters={width:e,height:t,depth:n,widthSegments:r,heightSegments:i,depthSegments:a};let o=this;r=Math.floor(r),i=Math.floor(i),a=Math.floor(a);let s=[],c=[],l=[],u=[],d=0,f=0;p(`z`,`y`,`x`,-1,-1,n,t,e,a,i,0),p(`z`,`y`,`x`,1,-1,n,t,-e,a,i,1),p(`x`,`z`,`y`,1,1,e,n,t,r,a,2),p(`x`,`z`,`y`,1,-1,e,n,-t,r,a,3),p(`x`,`y`,`z`,1,-1,e,t,n,r,i,4),p(`x`,`y`,`z`,-1,-1,e,t,-n,r,i,5),this.setIndex(s),this.setAttribute(`position`,new rh(c,3)),this.setAttribute(`normal`,new rh(l,3)),this.setAttribute(`uv`,new rh(u,2));function p(e,t,n,r,i,a,p,m,h,g,_){let v=a/h,y=p/g,b=a/2,x=p/2,S=m/2,C=h+1,w=g+1,T=0,E=0,D=new Z;for(let a=0;a<w;a++){let o=a*y-x;for(let s=0;s<C;s++)D[e]=(s*v-b)*r,D[t]=o*i,D[n]=S,c.push(D.x,D.y,D.z),D[e]=0,D[t]=0,D[n]=m>0?1:-1,l.push(D.x,D.y,D.z),u.push(s/h),u.push(1-a/g),T+=1}for(let e=0;e<g;e++)for(let t=0;t<h;t++){let n=d+t+C*e,r=d+t+C*(e+1),i=d+(t+1)+C*(e+1),a=d+(t+1)+C*e;s.push(n,r,a),s.push(r,i,a),E+=6}o.addGroup(f,E,_),f+=E,d+=T}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(t){return new e(t.width,t.height,t.depth,t.widthSegments,t.heightSegments,t.depthSegments)}},mg=class e extends hh{constructor(e=1,t=1,n=1,r=1){super(),this.type=`PlaneGeometry`,this.parameters={width:e,height:t,widthSegments:n,heightSegments:r};let i=e/2,a=t/2,o=Math.floor(n),s=Math.floor(r),c=o+1,l=s+1,u=e/o,d=t/s,f=[],p=[],m=[],h=[];for(let e=0;e<l;e++){let t=e*d-a;for(let n=0;n<c;n++){let r=n*u-i;p.push(r,-t,0),m.push(0,0,1),h.push(n/o),h.push(1-e/s)}}for(let e=0;e<s;e++)for(let t=0;t<o;t++){let n=t+c*e,r=t+c*(e+1),i=t+1+c*(e+1),a=t+1+c*e;f.push(n,r,a),f.push(r,i,a)}this.setIndex(f),this.setAttribute(`position`,new rh(p,3)),this.setAttribute(`normal`,new rh(m,3)),this.setAttribute(`uv`,new rh(h,2))}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(t){return new e(t.width,t.height,t.widthSegments,t.heightSegments)}};function hg(e){let t={};for(let n in e){t[n]={};for(let r in e[n]){let i=e[n][r];if(_g(i))i.isRenderTargetTexture?(Y(`UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms().`),t[n][r]=null):t[n][r]=i.clone();else if(Array.isArray(i))if(_g(i[0])){let e=[];for(let t=0,n=i.length;t<n;t++)e[t]=i[t].clone();t[n][r]=e}else t[n][r]=i.slice();else t[n][r]=i}}return t}function gg(e){let t={};for(let n=0;n<e.length;n++){let r=hg(e[n]);for(let e in r)t[e]=r[e]}return t}function _g(e){return e&&(e.isColor||e.isMatrix3||e.isMatrix4||e.isVector2||e.isVector3||e.isVector4||e.isTexture||e.isQuaternion)}function vg(e){let t=[];for(let n=0;n<e.length;n++)t.push(e[n].clone());return t}function yg(e){let t=e.getRenderTarget();return t===null?e.outputColorSpace:t.isXRRenderTarget===!0?t.texture.colorSpace:Sp.workingColorSpace}var bg={clone:hg,merge:gg},xg=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,Sg=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`,Cg=class extends _h{constructor(e){super(),this.isShaderMaterial=!0,this.type=`ShaderMaterial`,this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=xg,this.fragmentShader=Sg,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,e!==void 0&&this.setValues(e)}copy(e){return super.copy(e),this.fragmentShader=e.fragmentShader,this.vertexShader=e.vertexShader,this.uniforms=hg(e.uniforms),this.uniformsGroups=vg(e.uniformsGroups),this.defines=Object.assign({},e.defines),this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.fog=e.fog,this.lights=e.lights,this.clipping=e.clipping,this.extensions=Object.assign({},e.extensions),this.glslVersion=e.glslVersion,this.defaultAttributeValues=Object.assign({},e.defaultAttributeValues),this.index0AttributeName=e.index0AttributeName,this.uniformsNeedUpdate=e.uniformsNeedUpdate,this}toJSON(e){let t=super.toJSON(e);t.glslVersion=this.glslVersion,t.uniforms={};for(let n in this.uniforms){let r=this.uniforms[n].value;r&&r.isTexture?t.uniforms[n]={type:`t`,value:r.toJSON(e).uuid}:r&&r.isColor?t.uniforms[n]={type:`c`,value:r.getHex()}:r&&r.isVector2?t.uniforms[n]={type:`v2`,value:r.toArray()}:r&&r.isVector3?t.uniforms[n]={type:`v3`,value:r.toArray()}:r&&r.isVector4?t.uniforms[n]={type:`v4`,value:r.toArray()}:r&&r.isMatrix3?t.uniforms[n]={type:`m3`,value:r.toArray()}:r&&r.isMatrix4?t.uniforms[n]={type:`m4`,value:r.toArray()}:t.uniforms[n]={value:r}}Object.keys(this.defines).length>0&&(t.defines=this.defines),t.vertexShader=this.vertexShader,t.fragmentShader=this.fragmentShader,t.lights=this.lights,t.clipping=this.clipping;let n={};for(let e in this.extensions)this.extensions[e]===!0&&(n[e]=!0);return Object.keys(n).length>0&&(t.extensions=n),t}fromJSON(e,t){if(super.fromJSON(e,t),e.uniforms!==void 0)for(let n in e.uniforms){let r=e.uniforms[n];switch(this.uniforms[n]={},r.type){case`t`:this.uniforms[n].value=t[r.value]||null;break;case`c`:this.uniforms[n].value=new ym().setHex(r.value);break;case`v2`:this.uniforms[n].value=new mp().fromArray(r.value);break;case`v3`:this.uniforms[n].value=new Z().fromArray(r.value);break;case`v4`:this.uniforms[n].value=new Np().fromArray(r.value);break;case`m3`:this.uniforms[n].value=new Q().fromArray(r.value);break;case`m4`:this.uniforms[n].value=new Rp().fromArray(r.value);break;default:this.uniforms[n].value=r.value}}if(e.defines!==void 0&&(this.defines=e.defines),e.vertexShader!==void 0&&(this.vertexShader=e.vertexShader),e.fragmentShader!==void 0&&(this.fragmentShader=e.fragmentShader),e.glslVersion!==void 0&&(this.glslVersion=e.glslVersion),e.extensions!==void 0)for(let t in e.extensions)this.extensions[t]=e.extensions[t];return e.lights!==void 0&&(this.lights=e.lights),e.clipping!==void 0&&(this.clipping=e.clipping),this}},wg=class extends Cg{constructor(e){super(e),this.isRawShaderMaterial=!0,this.type=`RawShaderMaterial`}},Tg=class extends _h{constructor(e){super(),this.isMeshPhongMaterial=!0,this.type=`MeshPhongMaterial`,this.color=new ym(16777215),this.specular=new ym(1118481),this.shininess=30,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new ym(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=0,this.normalScale=new mp(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Jp,this.combine=0,this.reflectivity=1,this.envMapIntensity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap=`round`,this.wireframeLinejoin=`round`,this.flatShading=!1,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.specular.copy(e.specular),this.shininess=e.shininess,this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.emissive.copy(e.emissive),this.emissiveMap=e.emissiveMap,this.emissiveIntensity=e.emissiveIntensity,this.bumpMap=e.bumpMap,this.bumpScale=e.bumpScale,this.normalMap=e.normalMap,this.normalMapType=e.normalMapType,this.normalScale.copy(e.normalScale),this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.specularMap=e.specularMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.combine=e.combine,this.reflectivity=e.reflectivity,this.envMapIntensity=e.envMapIntensity,this.refractionRatio=e.refractionRatio,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.flatShading=e.flatShading,this.fog=e.fog,this}},Eg=class extends _h{constructor(e){super(),this.isMeshDepthMaterial=!0,this.type=`MeshDepthMaterial`,this.depthPacking=zf,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(e)}copy(e){return super.copy(e),this.depthPacking=e.depthPacking,this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this}},Dg=class extends _h{constructor(e){super(),this.isMeshDistanceMaterial=!0,this.type=`MeshDistanceMaterial`,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(e)}copy(e){return super.copy(e),this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this}};function Og(e,t){return!e||e.constructor===t?e:typeof t.BYTES_PER_ELEMENT==`number`?new t(e):Array.prototype.slice.call(e)}var kg=class{constructor(e,t,n,r){this.parameterPositions=e,this._cachedIndex=0,this.resultBuffer=r===void 0?new t.constructor(n):r,this.sampleValues=t,this.valueSize=n,this.settings=null,this.DefaultSettings_={}}evaluate(e){let t=this.parameterPositions,n=this._cachedIndex,r=t[n],i=t[n-1];validate_interval:{seek:{let a;linear_scan:{forward_scan:if(!(e<r)){for(let a=n+2;;){if(r===void 0){if(e<i)break forward_scan;return n=t.length,this._cachedIndex=n,this.copySampleValue_(n-1)}if(n===a)break;if(i=r,r=t[++n],e<r)break seek}a=t.length;break linear_scan}if(!(e>=i)){let o=t[1];e<o&&(n=2,i=o);for(let a=n-2;;){if(i===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(n===a)break;if(r=i,i=t[--n-1],e>=i)break seek}a=n,n=0;break linear_scan}break validate_interval}for(;n<a;){let r=n+a>>>1;e<t[r]?a=r:n=r+1}if(r=t[n],i=t[n-1],i===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(r===void 0)return n=t.length,this._cachedIndex=n,this.copySampleValue_(n-1)}this._cachedIndex=n,this.intervalChanged_(n,i,r)}return this.interpolate_(n,i,e,r)}getSettings_(){return this.settings||this.DefaultSettings_}copySampleValue_(e){let t=this.resultBuffer,n=this.sampleValues,r=this.valueSize,i=e*r;for(let e=0;e!==r;++e)t[e]=n[i+e];return t}interpolate_(){throw Error(`THREE.Interpolant: Call to abstract method.`)}intervalChanged_(){}},Ag=class extends kg{constructor(e,t,n,r){super(e,t,n,r),this._weightPrev=-0,this._offsetPrev=-0,this._weightNext=-0,this._offsetNext=-0,this.DefaultSettings_={endingStart:If,endingEnd:If}}intervalChanged_(e,t,n){let r=this.parameterPositions,i=e-2,a=e+1,o=r[i],s=r[a];if(o===void 0)switch(this.getSettings_().endingStart){case Lf:i=e,o=2*t-n;break;case Rf:i=r.length-2,o=t+r[i]-r[i+1];break;default:i=e,o=n}if(s===void 0)switch(this.getSettings_().endingEnd){case Lf:a=e,s=2*n-t;break;case Rf:a=1,s=n+r[1]-r[0];break;default:a=e-1,s=t}let c=(n-t)*.5,l=this.valueSize;this._weightPrev=c/(t-o),this._weightNext=c/(s-n),this._offsetPrev=i*l,this._offsetNext=a*l}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=this._offsetPrev,u=this._offsetNext,d=this._weightPrev,f=this._weightNext,p=(n-t)/(r-t),m=p*p,h=m*p,g=-d*h+2*d*m-d*p,_=(1+d)*h+(-1.5-2*d)*m+(-.5+d)*p+1,v=(-1-f)*h+(1.5+f)*m+.5*p,y=f*h-f*m;for(let e=0;e!==o;++e)i[e]=g*a[l+e]+_*a[c+e]+v*a[s+e]+y*a[u+e];return i}},jg=class extends kg{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=(n-t)/(r-t),u=1-l;for(let e=0;e!==o;++e)i[e]=a[c+e]*u+a[s+e]*l;return i}},Mg=class extends kg{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e){return this.copySampleValue_(e-1)}},Ng=class extends kg{interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=this.inTangents,u=this.outTangents;if(!l||!u){let e=(n-t)/(r-t),l=1-e;for(let t=0;t!==o;++t)i[t]=a[c+t]*l+a[s+t]*e;return i}let d=o*2,f=e-1;for(let p=0;p!==o;++p){let o=a[c+p],m=a[s+p],h=f*d+p*2,g=u[h],_=u[h+1],v=e*d+p*2,y=l[v],b=l[v+1],x=(n-t)/(r-t),S,C,w,T,E;for(let e=0;e<8;e++){S=x*x,C=S*x,w=1-x,T=w*w,E=T*w;let e=E*t+3*T*x*g+3*w*S*y+C*r-n;if(Math.abs(e)<1e-10)break;let i=3*T*(g-t)+6*w*x*(y-g)+3*S*(r-y);if(Math.abs(i)<1e-10)break;x-=e/i,x=Math.max(0,Math.min(1,x))}i[p]=E*o+3*T*x*_+3*w*S*b+C*m}return i}},Pg=class{constructor(e,t,n,r){if(e===void 0)throw Error(`THREE.KeyframeTrack: track name is undefined`);if(t===void 0||t.length===0)throw Error(`THREE.KeyframeTrack: no keyframes in track named `+e);this.name=e,this.times=Og(t,this.TimeBufferType),this.values=Og(n,this.ValueBufferType),this.setInterpolation(r||this.DefaultInterpolation)}static toJSON(e){let t=e.constructor,n;if(t.toJSON!==this.toJSON)n=t.toJSON(e);else{n={name:e.name,times:Og(e.times,Array),values:Og(e.values,Array)};let t=e.getInterpolation();t!==e.DefaultInterpolation&&(n.interpolation=t)}return n.type=e.ValueTypeName,n}InterpolantFactoryMethodDiscrete(e){return new Mg(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodLinear(e){return new jg(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodSmooth(e){return new Ag(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodBezier(e){let t=new Ng(this.times,this.values,this.getValueSize(),e);return this.settings&&(t.inTangents=this.settings.inTangents,t.outTangents=this.settings.outTangents),t}setInterpolation(e){let t;switch(e){case Mf:t=this.InterpolantFactoryMethodDiscrete;break;case Nf:t=this.InterpolantFactoryMethodLinear;break;case Pf:t=this.InterpolantFactoryMethodSmooth;break;case Ff:t=this.InterpolantFactoryMethodBezier;break}if(t===void 0){let t=`unsupported interpolation for `+this.ValueTypeName+` keyframe track named `+this.name;if(this.createInterpolant===void 0)if(e!==this.DefaultInterpolation)this.setInterpolation(this.DefaultInterpolation);else throw Error(t);return Y(`KeyframeTrack:`,t),this}return this.createInterpolant=t,this}getInterpolation(){switch(this.createInterpolant){case this.InterpolantFactoryMethodDiscrete:return Mf;case this.InterpolantFactoryMethodLinear:return Nf;case this.InterpolantFactoryMethodSmooth:return Pf;case this.InterpolantFactoryMethodBezier:return Ff}}getValueSize(){return this.values.length/this.times.length}shift(e){if(e!==0){let t=this.times;for(let n=0,r=t.length;n!==r;++n)t[n]+=e}return this}scale(e){if(e!==1){let t=this.times;for(let n=0,r=t.length;n!==r;++n)t[n]*=e}return this}trim(e,t){let n=this.times,r=n.length,i=0,a=r-1;for(;i!==r&&n[i]<e;)++i;for(;a!==-1&&n[a]>t;)--a;if(++a,i!==0||a!==r){i>=a&&(a=Math.max(a,1),i=a-1);let e=this.getValueSize();this.times=n.slice(i,a),this.values=this.values.slice(i*e,a*e)}return this}validate(){let e=!0,t=this.getValueSize();t-Math.floor(t)!==0&&(X(`KeyframeTrack: Invalid value size in track.`,this),e=!1);let n=this.times,r=this.values,i=n.length;i===0&&(X(`KeyframeTrack: Track is empty.`,this),e=!1);let a=null;for(let t=0;t!==i;t++){let r=n[t];if(typeof r==`number`&&isNaN(r)){X(`KeyframeTrack: Time is not a valid number.`,this,t,r),e=!1;break}if(a!==null&&a>r){X(`KeyframeTrack: Out of order keys.`,this,t,r,a),e=!1;break}a=r}if(r!==void 0&&Jf(r))for(let t=0,n=r.length;t!==n;++t){let n=r[t];if(isNaN(n)){X(`KeyframeTrack: Value is not a valid number.`,this,t,n),e=!1;break}}return e}optimize(){let e=this.times.slice(),t=this.values.slice(),n=this.getValueSize(),r=this.getInterpolation()===Pf,i=e.length-1,a=1;for(let o=1;o<i;++o){let i=!1,s=e[o];if(s!==e[o+1]&&(o!==1||s!==e[0]))if(r)i=!0;else{let e=o*n,r=e-n,a=e+n;for(let o=0;o!==n;++o){let n=t[e+o];if(n!==t[r+o]||n!==t[a+o]){i=!0;break}}}if(i){if(o!==a){e[a]=e[o];let r=o*n,i=a*n;for(let e=0;e!==n;++e)t[i+e]=t[r+e]}++a}}if(i>0){e[a]=e[i];for(let e=i*n,r=a*n,o=0;o!==n;++o)t[r+o]=t[e+o];++a}return a===e.length?(this.times=e,this.values=t):(this.times=e.slice(0,a),this.values=t.slice(0,a*n)),this}clone(){let e=this.times.slice(),t=this.values.slice(),n=this.constructor,r=new n(this.name,e,t);return r.createInterpolant=this.createInterpolant,r}};Pg.prototype.ValueTypeName=``,Pg.prototype.TimeBufferType=Float32Array,Pg.prototype.ValueBufferType=Float32Array,Pg.prototype.DefaultInterpolation=Nf;var Fg=class extends Pg{constructor(e,t,n){super(e,t,n)}};Fg.prototype.ValueTypeName=`bool`,Fg.prototype.ValueBufferType=Array,Fg.prototype.DefaultInterpolation=Mf,Fg.prototype.InterpolantFactoryMethodLinear=void 0,Fg.prototype.InterpolantFactoryMethodSmooth=void 0;var Ig=class extends Pg{constructor(e,t,n,r){super(e,t,n,r)}};Ig.prototype.ValueTypeName=`color`;var Lg=class extends Pg{constructor(e,t,n,r){super(e,t,n,r)}};Lg.prototype.ValueTypeName=`number`;var Rg=class extends kg{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=(n-t)/(r-t),c=e*o;for(let e=c+o;c!==e;c+=4)hp.slerpFlat(i,0,a,c-o,a,c,s);return i}},zg=class extends Pg{constructor(e,t,n,r){super(e,t,n,r)}InterpolantFactoryMethodLinear(e){return new Rg(this.times,this.values,this.getValueSize(),e)}};zg.prototype.ValueTypeName=`quaternion`,zg.prototype.InterpolantFactoryMethodSmooth=void 0;var Bg=class extends Pg{constructor(e,t,n){super(e,t,n)}};Bg.prototype.ValueTypeName=`string`,Bg.prototype.ValueBufferType=Array,Bg.prototype.DefaultInterpolation=Mf,Bg.prototype.InterpolantFactoryMethodLinear=void 0,Bg.prototype.InterpolantFactoryMethodSmooth=void 0;var Vg=class extends Pg{constructor(e,t,n,r){super(e,t,n,r)}};Vg.prototype.ValueTypeName=`vector`;var Hg=new class{constructor(e,t,n){let r=this,i=!1,a=0,o=0,s,c=[];this.onStart=void 0,this.onLoad=e,this.onProgress=t,this.onError=n,this._abortController=null,this.itemStart=function(e){o++,i===!1&&r.onStart!==void 0&&r.onStart(e,a,o),i=!0},this.itemEnd=function(e){a++,r.onProgress!==void 0&&r.onProgress(e,a,o),a===o&&(i=!1,r.onLoad!==void 0&&r.onLoad())},this.itemError=function(e){r.onError!==void 0&&r.onError(e)},this.resolveURL=function(e){return e=e.normalize(`NFC`),s?s(e):e},this.setURLModifier=function(e){return s=e,this},this.addHandler=function(e,t){return c.push(e,t),this},this.removeHandler=function(e){let t=c.indexOf(e);return t!==-1&&c.splice(t,2),this},this.getHandler=function(e){for(let t=0,n=c.length;t<n;t+=2){let n=c[t],r=c[t+1];if(n.global&&(n.lastIndex=0),n.test(e))return r}return null},this.abort=function(){return this.abortController.abort(),this._abortController=null,this}}get abortController(){return this._abortController||=new AbortController,this._abortController}},Ug=class{constructor(e){this.manager=e===void 0?Hg:e,this.crossOrigin=`anonymous`,this.withCredentials=!1,this.path=``,this.resourcePath=``,this.requestHeader={},typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}load(){}loadAsync(e,t){let n=this;return new Promise(function(r,i){n.load(e,r,t,i)})}parse(){}setCrossOrigin(e){return this.crossOrigin=e,this}setWithCredentials(e){return this.withCredentials=e,this}setPath(e){return this.path=e,this}setResourcePath(e){return this.resourcePath=e,this}setRequestHeader(e){return this.requestHeader=e,this}abort(){return this}};Ug.DEFAULT_MATERIAL_NAME=`__DEFAULT`;var Wg=class extends dm{constructor(e,t=1){super(),this.isLight=!0,this.type=`Light`,this.color=new ym(e),this.intensity=t}dispose(){this.dispatchEvent({type:`dispose`})}copy(e,t){return super.copy(e,t),this.color.copy(e.color),this.intensity=e.intensity,this}toJSON(e){let t=super.toJSON(e);return t.object.color=this.color.getHex(),t.object.intensity=this.intensity,t}},Gg=new Rp,Kg=new Z,qg=new Z,Jg=class{constructor(e){this.camera=e,this.intensity=1,this.bias=0,this.biasNode=null,this.normalBias=0,this.radius=1,this.blurSamples=8,this.mapSize=new mp(512,512),this.mapType=Ed,this.map=null,this.mapPass=null,this.matrix=new Rp,this.autoUpdate=!0,this.needsUpdate=!1,this._frustum=new Yh,this._frameExtents=new mp(1,1),this._viewportCount=1,this._viewports=[new Np(0,0,1,1)]}getViewportCount(){return this._viewportCount}getFrustum(){return this._frustum}updateMatrices(e){let t=this.camera,n=this.matrix;Kg.setFromMatrixPosition(e.matrixWorld),t.position.copy(Kg),qg.setFromMatrixPosition(e.target.matrixWorld),t.lookAt(qg),t.updateMatrixWorld(),Gg.multiplyMatrices(t.projectionMatrix,t.matrixWorldInverse),this._frustum.setFromProjectionMatrix(Gg,t.coordinateSystem,t.reversedDepth),t.coordinateSystem===2001||t.reversedDepth?n.set(.5,0,0,.5,0,.5,0,.5,0,0,1,0,0,0,0,1):n.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1),n.multiply(Gg)}getViewport(e){return this._viewports[e]}getFrameExtents(){return this._frameExtents}dispose(){this.map&&this.map.dispose(),this.mapPass&&this.mapPass.dispose()}copy(e){return this.camera=e.camera.clone(),this.intensity=e.intensity,this.bias=e.bias,this.radius=e.radius,this.autoUpdate=e.autoUpdate,this.needsUpdate=e.needsUpdate,this.normalBias=e.normalBias,this.blurSamples=e.blurSamples,this.mapSize.copy(e.mapSize),this.biasNode=e.biasNode,this}clone(){return new this.constructor().copy(this)}toJSON(){let e={};return this.intensity!==1&&(e.intensity=this.intensity),this.bias!==0&&(e.bias=this.bias),this.normalBias!==0&&(e.normalBias=this.normalBias),this.radius!==1&&(e.radius=this.radius),(this.mapSize.x!==512||this.mapSize.y!==512)&&(e.mapSize=this.mapSize.toArray()),e.camera=this.camera.toJSON(!1).object,delete e.camera.matrix,e}},Yg=new Z,Xg=new hp,Zg=new Z,Qg=class extends dm{constructor(){super(),this.isCamera=!0,this.type=`Camera`,this.matrixWorldInverse=new Rp,this.projectionMatrix=new Rp,this.projectionMatrixInverse=new Rp,this.coordinateSystem=Kf,this._reversedDepth=!1}get reversedDepth(){return this._reversedDepth}copy(e,t){return super.copy(e,t),this.matrixWorldInverse.copy(e.matrixWorldInverse),this.projectionMatrix.copy(e.projectionMatrix),this.projectionMatrixInverse.copy(e.projectionMatrixInverse),this.coordinateSystem=e.coordinateSystem,this}getWorldDirection(e){return super.getWorldDirection(e).negate()}updateMatrixWorld(e){super.updateMatrixWorld(e),this.matrixWorld.decompose(Yg,Xg,Zg),Zg.x===1&&Zg.y===1&&Zg.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Yg,Xg,Zg.set(1,1,1)).invert()}updateWorldMatrix(e,t,n=!1){super.updateWorldMatrix(e,t,n),this.matrixWorld.decompose(Yg,Xg,Zg),Zg.x===1&&Zg.y===1&&Zg.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Yg,Xg,Zg.set(1,1,1)).invert()}clone(){return new this.constructor().copy(this)}},$g=new Z,e_=new mp,t_=new mp,n_=class extends Qg{constructor(e=50,t=1,n=.1,r=2e3){super(),this.isPerspectiveCamera=!0,this.type=`PerspectiveCamera`,this.fov=e,this.zoom=1,this.near=n,this.far=r,this.focus=10,this.aspect=t,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.fov=e.fov,this.zoom=e.zoom,this.near=e.near,this.far=e.far,this.focus=e.focus,this.aspect=e.aspect,this.view=e.view===null?null:Object.assign({},e.view),this.filmGauge=e.filmGauge,this.filmOffset=e.filmOffset,this}setFocalLength(e){let t=.5*this.getFilmHeight()/e;this.fov=sp*2*Math.atan(t),this.updateProjectionMatrix()}getFocalLength(){let e=Math.tan(op*.5*this.fov);return .5*this.getFilmHeight()/e}getEffectiveFOV(){return sp*2*Math.atan(Math.tan(op*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(e,t,n){$g.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),t.set($g.x,$g.y).multiplyScalar(-e/$g.z),$g.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),n.set($g.x,$g.y).multiplyScalar(-e/$g.z)}getViewSize(e,t){return this.getViewBounds(e,e_,t_),t.subVectors(t_,e_)}setViewOffset(e,t,n,r,i,a){this.aspect=e/t,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=n,this.view.offsetY=r,this.view.width=i,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let e=this.near,t=e*Math.tan(op*.5*this.fov)/this.zoom,n=2*t,r=this.aspect*n,i=-.5*r,a=this.view;if(this.view!==null&&this.view.enabled){let e=a.fullWidth,o=a.fullHeight;i+=a.offsetX*r/e,t-=a.offsetY*n/o,r*=a.width/e,n*=a.height/o}let o=this.filmOffset;o!==0&&(i+=e*o/this.getFilmWidth()),this.projectionMatrix.makePerspective(i,i+r,t,t-n,e,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){let t=super.toJSON(e);return t.object.fov=this.fov,t.object.zoom=this.zoom,t.object.near=this.near,t.object.far=this.far,t.object.focus=this.focus,t.object.aspect=this.aspect,this.view!==null&&(t.object.view=Object.assign({},this.view)),t.object.filmGauge=this.filmGauge,t.object.filmOffset=this.filmOffset,t}},r_=class extends Qg{constructor(e=-1,t=1,n=1,r=-1,i=.1,a=2e3){super(),this.isOrthographicCamera=!0,this.type=`OrthographicCamera`,this.zoom=1,this.view=null,this.left=e,this.right=t,this.top=n,this.bottom=r,this.near=i,this.far=a,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.left=e.left,this.right=e.right,this.top=e.top,this.bottom=e.bottom,this.near=e.near,this.far=e.far,this.zoom=e.zoom,this.view=e.view===null?null:Object.assign({},e.view),this}setViewOffset(e,t,n,r,i,a){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=n,this.view.offsetY=r,this.view.width=i,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let e=(this.right-this.left)/(2*this.zoom),t=(this.top-this.bottom)/(2*this.zoom),n=(this.right+this.left)/2,r=(this.top+this.bottom)/2,i=n-e,a=n+e,o=r+t,s=r-t;if(this.view!==null&&this.view.enabled){let e=(this.right-this.left)/this.view.fullWidth/this.zoom,t=(this.top-this.bottom)/this.view.fullHeight/this.zoom;i+=e*this.view.offsetX,a=i+e*this.view.width,o-=t*this.view.offsetY,s=o-t*this.view.height}this.projectionMatrix.makeOrthographic(i,a,o,s,this.near,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){let t=super.toJSON(e);return t.object.zoom=this.zoom,t.object.left=this.left,t.object.right=this.right,t.object.top=this.top,t.object.bottom=this.bottom,t.object.near=this.near,t.object.far=this.far,this.view!==null&&(t.object.view=Object.assign({},this.view)),t}},i_=class extends Jg{constructor(){super(new r_(-5,5,5,-5,.5,500)),this.isDirectionalLightShadow=!0}},a_=class extends Wg{constructor(e,t){super(e,t),this.isDirectionalLight=!0,this.type=`DirectionalLight`,this.position.copy(dm.DEFAULT_UP),this.updateMatrix(),this.target=new dm,this.shadow=new i_}dispose(){super.dispose(),this.shadow.dispose()}copy(e){return super.copy(e),this.target=e.target.clone(),this.shadow=e.shadow.clone(),this}toJSON(e){let t=super.toJSON(e);return t.object.shadow=this.shadow.toJSON(),t.object.target=this.target.uuid,t}},o_=class extends Wg{constructor(e,t){super(e,t),this.isAmbientLight=!0,this.type=`AmbientLight`}},s_=-90,c_=1,l_=class extends dm{constructor(e,t,n){super(),this.type=`CubeCamera`,this.renderTarget=n,this.coordinateSystem=null,this.activeMipmapLevel=0;let r=new n_(s_,c_,e,t);r.layers=this.layers,this.add(r);let i=new n_(s_,c_,e,t);i.layers=this.layers,this.add(i);let a=new n_(s_,c_,e,t);a.layers=this.layers,this.add(a);let o=new n_(s_,c_,e,t);o.layers=this.layers,this.add(o);let s=new n_(s_,c_,e,t);s.layers=this.layers,this.add(s);let c=new n_(s_,c_,e,t);c.layers=this.layers,this.add(c)}updateCoordinateSystem(){let e=this.coordinateSystem,t=this.children.concat(),[n,r,i,a,o,s]=t;for(let e of t)this.remove(e);if(e===2e3)n.up.set(0,1,0),n.lookAt(1,0,0),r.up.set(0,1,0),r.lookAt(-1,0,0),i.up.set(0,0,-1),i.lookAt(0,1,0),a.up.set(0,0,1),a.lookAt(0,-1,0),o.up.set(0,1,0),o.lookAt(0,0,1),s.up.set(0,1,0),s.lookAt(0,0,-1);else if(e===2001)n.up.set(0,-1,0),n.lookAt(-1,0,0),r.up.set(0,-1,0),r.lookAt(1,0,0),i.up.set(0,0,1),i.lookAt(0,1,0),a.up.set(0,0,-1),a.lookAt(0,-1,0),o.up.set(0,-1,0),o.lookAt(0,0,1),s.up.set(0,-1,0),s.lookAt(0,0,-1);else throw Error(`THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: `+e);for(let e of t)this.add(e),e.updateMatrixWorld()}update(e,t){this.parent===null&&this.updateMatrixWorld();let{renderTarget:n,activeMipmapLevel:r}=this;this.coordinateSystem!==e.coordinateSystem&&(this.coordinateSystem=e.coordinateSystem,this.updateCoordinateSystem());let[i,a,o,s,c,l]=this.children,u=e.getRenderTarget(),d=e.getActiveCubeFace(),f=e.getActiveMipmapLevel(),p=e.xr.enabled;e.xr.enabled=!1;let m=n.texture.generateMipmaps;n.texture.generateMipmaps=!1;let h=!1;h=e.isWebGLRenderer===!0?e.state.buffers.depth.getReversed():e.reversedDepthBuffer,e.setRenderTarget(n,0,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,i),e.setRenderTarget(n,1,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,a),e.setRenderTarget(n,2,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,o),e.setRenderTarget(n,3,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,s),e.setRenderTarget(n,4,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,c),n.texture.generateMipmaps=m,e.setRenderTarget(n,5,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,l),e.setRenderTarget(u,d,f),e.xr.enabled=p,n.texture.needsPMREMUpdate=!0}},u_=class extends n_{constructor(e=[]){super(),this.isArrayCamera=!0,this.isMultiViewCamera=!1,this.cameras=e}},d_=`\\[\\]\\.:\\/`,f_=RegExp(`[\\[\\]\\.:\\/]`,`g`),p_=`[^\\[\\]\\.:\\/]`,m_=`[^`+d_.replace(`\\.`,``)+`]`,h_=`((?:WC+[\\/:])*)`.replace(`WC`,p_),g_=`(WCOD+)?`.replace(`WCOD`,m_),__=`(?:\\.(WC+)(?:\\[(.+)\\])?)?`.replace(`WC`,p_),v_=`\\.(WC+)(?:\\[(.+)\\])?`.replace(`WC`,p_),y_=RegExp(`^`+h_+g_+__+v_+`$`),b_=[`material`,`materials`,`bones`,`map`],x_=class{constructor(e,t,n){let r=n||S_.parseTrackName(t);this._targetGroup=e,this._bindings=e.subscribe_(t,r)}getValue(e,t){this.bind();let n=this._targetGroup.nCachedObjects_,r=this._bindings[n];r!==void 0&&r.getValue(e,t)}setValue(e,t){let n=this._bindings;for(let r=this._targetGroup.nCachedObjects_,i=n.length;r!==i;++r)n[r].setValue(e,t)}bind(){let e=this._bindings;for(let t=this._targetGroup.nCachedObjects_,n=e.length;t!==n;++t)e[t].bind()}unbind(){let e=this._bindings;for(let t=this._targetGroup.nCachedObjects_,n=e.length;t!==n;++t)e[t].unbind()}},S_=class e{constructor(t,n,r){this.path=n,this.parsedPath=r||e.parseTrackName(n),this.node=e.findNode(t,this.parsedPath.nodeName),this.rootNode=t,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}static create(t,n,r){return t&&t.isAnimationObjectGroup?new e.Composite(t,n,r):new e(t,n,r)}static sanitizeNodeName(e){return e.replace(/\s/g,`_`).replace(f_,``)}static parseTrackName(e){let t=y_.exec(e);if(t===null)throw Error(`THREE.PropertyBinding: Cannot parse trackName: `+e);let n={nodeName:t[2],objectName:t[3],objectIndex:t[4],propertyName:t[5],propertyIndex:t[6]},r=n.nodeName&&n.nodeName.lastIndexOf(`.`);if(r!==void 0&&r!==-1){let e=n.nodeName.substring(r+1);b_.indexOf(e)!==-1&&(n.nodeName=n.nodeName.substring(0,r),n.objectName=e)}if(n.propertyName===null||n.propertyName.length===0)throw Error(`THREE.PropertyBinding: can not parse propertyName from trackName: `+e);return n}static findNode(e,t){if(t===void 0||t===``||t===`.`||t===-1||t===e.name||t===e.uuid)return e;if(e.skeleton){let n=e.skeleton.getBoneByName(t);if(n!==void 0)return n}if(e.children){let n=function(e){for(let r=0;r<e.length;r++){let i=e[r];if(i.name===t||i.uuid===t)return i;let a=n(i.children);if(a)return a}return null},r=n(e.children);if(r)return r}return null}_getValue_unavailable(){}_setValue_unavailable(){}_getValue_direct(e,t){e[t]=this.targetObject[this.propertyName]}_getValue_array(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)e[t++]=n[r]}_getValue_arrayElement(e,t){e[t]=this.resolvedProperty[this.propertyIndex]}_getValue_toArray(e,t){this.resolvedProperty.toArray(e,t)}_setValue_direct(e,t){this.targetObject[this.propertyName]=e[t]}_setValue_direct_setNeedsUpdate(e,t){this.targetObject[this.propertyName]=e[t],this.targetObject.needsUpdate=!0}_setValue_direct_setMatrixWorldNeedsUpdate(e,t){this.targetObject[this.propertyName]=e[t],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_array(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++]}_setValue_array_setNeedsUpdate(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++];this.targetObject.needsUpdate=!0}_setValue_array_setMatrixWorldNeedsUpdate(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++];this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_arrayElement(e,t){this.resolvedProperty[this.propertyIndex]=e[t]}_setValue_arrayElement_setNeedsUpdate(e,t){this.resolvedProperty[this.propertyIndex]=e[t],this.targetObject.needsUpdate=!0}_setValue_arrayElement_setMatrixWorldNeedsUpdate(e,t){this.resolvedProperty[this.propertyIndex]=e[t],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_fromArray(e,t){this.resolvedProperty.fromArray(e,t)}_setValue_fromArray_setNeedsUpdate(e,t){this.resolvedProperty.fromArray(e,t),this.targetObject.needsUpdate=!0}_setValue_fromArray_setMatrixWorldNeedsUpdate(e,t){this.resolvedProperty.fromArray(e,t),this.targetObject.matrixWorldNeedsUpdate=!0}_getValue_unbound(e,t){this.bind(),this.getValue(e,t)}_setValue_unbound(e,t){this.bind(),this.setValue(e,t)}bind(){let t=this.node,n=this.parsedPath,r=n.objectName,i=n.propertyName,a=n.propertyIndex;if(t||(t=e.findNode(this.rootNode,n.nodeName),this.node=t),this.getValue=this._getValue_unavailable,this.setValue=this._setValue_unavailable,!t){Y(`PropertyBinding: No target node found for track: `+this.path+`.`);return}if(r){let e=n.objectIndex;switch(r){case`materials`:if(!t.material){X(`PropertyBinding: Can not bind to material as node does not have a material.`,this);return}if(!t.material.materials){X(`PropertyBinding: Can not bind to material.materials as node.material does not have a materials array.`,this);return}t=t.material.materials;break;case`bones`:if(!t.skeleton){X(`PropertyBinding: Can not bind to bones as node does not have a skeleton.`,this);return}t=t.skeleton.bones;for(let n=0;n<t.length;n++)if(t[n].name===e){e=n;break}break;case`map`:if(`map`in t){t=t.map;break}if(!t.material){X(`PropertyBinding: Can not bind to material as node does not have a material.`,this);return}if(!t.material.map){X(`PropertyBinding: Can not bind to material.map as node.material does not have a map.`,this);return}t=t.material.map;break;default:if(t[r]===void 0){X(`PropertyBinding: Can not bind to objectName of node undefined.`,this);return}t=t[r]}if(e!==void 0){if(t[e]===void 0){X(`PropertyBinding: Trying to bind to objectIndex of objectName, but is undefined.`,this,t);return}t=t[e]}}let o=t[i];if(o===void 0){let e=n.nodeName;X(`PropertyBinding: Trying to update property for track: `+e+`.`+i+` but it wasn't found.`,t);return}let s=this.Versioning.None;this.targetObject=t,t.isMaterial===!0?s=this.Versioning.NeedsUpdate:t.isObject3D===!0&&(s=this.Versioning.MatrixWorldNeedsUpdate);let c=this.BindingType.Direct;if(a!==void 0){if(i===`morphTargetInfluences`){if(!t.geometry){X(`PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.`,this);return}if(!t.geometry.morphAttributes){X(`PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.morphAttributes.`,this);return}t.morphTargetDictionary[a]!==void 0&&(a=t.morphTargetDictionary[a])}c=this.BindingType.ArrayElement,this.resolvedProperty=o,this.propertyIndex=a}else o.fromArray!==void 0&&o.toArray!==void 0?(c=this.BindingType.HasFromToArray,this.resolvedProperty=o):Array.isArray(o)?(c=this.BindingType.EntireArray,this.resolvedProperty=o):this.propertyName=i;this.getValue=this.GetterByBindingType[c],this.setValue=this.SetterByBindingTypeAndVersioning[c][s]}unbind(){this.node=null,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}};S_.Composite=x_,S_.prototype.BindingType={Direct:0,EntireArray:1,ArrayElement:2,HasFromToArray:3},S_.prototype.Versioning={None:0,NeedsUpdate:1,MatrixWorldNeedsUpdate:2},S_.prototype.GetterByBindingType=[S_.prototype._getValue_direct,S_.prototype._getValue_array,S_.prototype._getValue_arrayElement,S_.prototype._getValue_toArray],S_.prototype.SetterByBindingTypeAndVersioning=[[S_.prototype._setValue_direct,S_.prototype._setValue_direct_setNeedsUpdate,S_.prototype._setValue_direct_setMatrixWorldNeedsUpdate],[S_.prototype._setValue_array,S_.prototype._setValue_array_setNeedsUpdate,S_.prototype._setValue_array_setMatrixWorldNeedsUpdate],[S_.prototype._setValue_arrayElement,S_.prototype._setValue_arrayElement_setNeedsUpdate,S_.prototype._setValue_arrayElement_setMatrixWorldNeedsUpdate],[S_.prototype._setValue_fromArray,S_.prototype._setValue_fromArray_setNeedsUpdate,S_.prototype._setValue_fromArray_setMatrixWorldNeedsUpdate]],class e{static{e.prototype.isMatrix2=!0}constructor(e,t,n,r){this.elements=[1,0,0,1],e!==void 0&&this.set(e,t,n,r)}identity(){return this.set(1,0,0,1),this}fromArray(e,t=0){for(let n=0;n<4;n++)this.elements[n]=e[n+t];return this}set(e,t,n,r){let i=this.elements;return i[0]=e,i[2]=t,i[1]=n,i[3]=r,this}};function C_(e,t,n,r){let i=w_(r);switch(n){case zd:return e*t;case Wd:return e*t/i.components*i.byteLength;case Gd:return e*t/i.components*i.byteLength;case Kd:return e*t*2/i.components*i.byteLength;case qd:return e*t*2/i.components*i.byteLength;case Bd:return e*t*3/i.components*i.byteLength;case Vd:return e*t*4/i.components*i.byteLength;case Jd:return e*t*4/i.components*i.byteLength;case Yd:case Xd:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*8;case Zd:case Qd:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case ef:case nf:return Math.max(e,16)*Math.max(t,8)/4;case $d:case tf:return Math.max(e,8)*Math.max(t,8)/2;case rf:case af:case sf:case cf:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*8;case of:case lf:case uf:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case df:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case ff:return Math.floor((e+4)/5)*Math.floor((t+3)/4)*16;case pf:return Math.floor((e+4)/5)*Math.floor((t+4)/5)*16;case mf:return Math.floor((e+5)/6)*Math.floor((t+4)/5)*16;case hf:return Math.floor((e+5)/6)*Math.floor((t+5)/6)*16;case gf:return Math.floor((e+7)/8)*Math.floor((t+4)/5)*16;case _f:return Math.floor((e+7)/8)*Math.floor((t+5)/6)*16;case vf:return Math.floor((e+7)/8)*Math.floor((t+7)/8)*16;case yf:return Math.floor((e+9)/10)*Math.floor((t+4)/5)*16;case bf:return Math.floor((e+9)/10)*Math.floor((t+5)/6)*16;case xf:return Math.floor((e+9)/10)*Math.floor((t+7)/8)*16;case Sf:return Math.floor((e+9)/10)*Math.floor((t+9)/10)*16;case Cf:return Math.floor((e+11)/12)*Math.floor((t+9)/10)*16;case wf:return Math.floor((e+11)/12)*Math.floor((t+11)/12)*16;case Tf:case Ef:case Df:return Math.ceil(e/4)*Math.ceil(t/4)*16;case Of:case kf:return Math.ceil(e/4)*Math.ceil(t/4)*8;case Af:case jf:return Math.ceil(e/4)*Math.ceil(t/4)*16}throw Error(`Unable to determine texture byte length for ${n} format.`)}function w_(e){switch(e){case Ed:case Dd:return{byteLength:1,components:1};case kd:case Od:case Nd:return{byteLength:2,components:1};case Pd:case Fd:return{byteLength:2,components:4};case jd:case Ad:case Md:return{byteLength:4,components:1};case Ld:case Rd:return{byteLength:4,components:3}}throw Error(`THREE.TextureUtils: Unknown texture type ${e}.`)}typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`register`,{detail:{revision:`185`}})),typeof window<`u`&&(window.__THREE__?Y(`WARNING: Multiple instances of Three.js being imported.`):window.__THREE__=`185`);function T_(){let e=null,t=!1,n=null,r=null;function i(t,a){n(t,a),r=e.requestAnimationFrame(i)}return{start:function(){t!==!0&&n!==null&&e!==null&&(r=e.requestAnimationFrame(i),t=!0)},stop:function(){e!==null&&e.cancelAnimationFrame(r),t=!1},setAnimationLoop:function(e){n=e},setContext:function(t){e=t}}}function E_(e){let t=new WeakMap;function n(t,n){let r=t.array,i=t.usage,a=r.byteLength,o=e.createBuffer();e.bindBuffer(n,o),e.bufferData(n,r,i),t.onUploadCallback();let s;if(r instanceof Float32Array)s=e.FLOAT;else if(typeof Float16Array<`u`&&r instanceof Float16Array)s=e.HALF_FLOAT;else if(r instanceof Uint16Array)s=t.isFloat16BufferAttribute?e.HALF_FLOAT:e.UNSIGNED_SHORT;else if(r instanceof Int16Array)s=e.SHORT;else if(r instanceof Uint32Array)s=e.UNSIGNED_INT;else if(r instanceof Int32Array)s=e.INT;else if(r instanceof Int8Array)s=e.BYTE;else if(r instanceof Uint8Array)s=e.UNSIGNED_BYTE;else if(r instanceof Uint8ClampedArray)s=e.UNSIGNED_BYTE;else throw Error(`THREE.WebGLAttributes: Unsupported buffer data format: `+r);return{buffer:o,type:s,bytesPerElement:r.BYTES_PER_ELEMENT,version:t.version,size:a}}function r(t,n,r){let i=n.array,a=n.updateRanges;if(e.bindBuffer(r,t),a.length===0)e.bufferSubData(r,0,i);else{a.sort((e,t)=>e.start-t.start);let t=0;for(let e=1;e<a.length;e++){let n=a[t],r=a[e];r.start<=n.start+n.count+1?n.count=Math.max(n.count,r.start+r.count-n.start):(++t,a[t]=r)}a.length=t+1;for(let t=0,n=a.length;t<n;t++){let n=a[t];e.bufferSubData(r,n.start*i.BYTES_PER_ELEMENT,i,n.start,n.count)}n.clearUpdateRanges()}n.onUploadCallback()}function i(e){return e.isInterleavedBufferAttribute&&(e=e.data),t.get(e)}function a(n){n.isInterleavedBufferAttribute&&(n=n.data);let r=t.get(n);r&&(e.deleteBuffer(r.buffer),t.delete(n))}function o(e,i){if(e.isInterleavedBufferAttribute&&(e=e.data),e.isGLBufferAttribute){let n=t.get(e);(!n||n.version<e.version)&&t.set(e,{buffer:e.buffer,type:e.type,bytesPerElement:e.elementSize,version:e.version});return}let a=t.get(e);if(a===void 0)t.set(e,n(e,i));else if(a.version<e.version){if(a.size!==e.array.byteLength)throw Error(`THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.`);r(a.buffer,e,i),a.version=e.version}}return{get:i,remove:a,update:o}}var D_={alphahash_fragment:`#ifdef USE_ALPHAHASH
	if ( diffuseColor.a < getAlphaHashThreshold( vPosition ) ) discard;
#endif`,alphahash_pars_fragment:`#ifdef USE_ALPHAHASH
	const float ALPHA_HASH_SCALE = 0.05;
	float hash2D( vec2 value ) {
		return fract( 1.0e4 * sin( 17.0 * value.x + 0.1 * value.y ) * ( 0.1 + abs( sin( 13.0 * value.y + value.x ) ) ) );
	}
	float hash3D( vec3 value ) {
		return hash2D( vec2( hash2D( value.xy ), value.z ) );
	}
	float getAlphaHashThreshold( vec3 position ) {
		float maxDeriv = max(
			length( dFdx( position.xyz ) ),
			length( dFdy( position.xyz ) )
		);
		float pixScale = 1.0 / ( ALPHA_HASH_SCALE * maxDeriv );
		vec2 pixScales = vec2(
			exp2( floor( log2( pixScale ) ) ),
			exp2( ceil( log2( pixScale ) ) )
		);
		vec2 alpha = vec2(
			hash3D( floor( pixScales.x * position.xyz ) ),
			hash3D( floor( pixScales.y * position.xyz ) )
		);
		float lerpFactor = fract( log2( pixScale ) );
		float x = ( 1.0 - lerpFactor ) * alpha.x + lerpFactor * alpha.y;
		float a = min( lerpFactor, 1.0 - lerpFactor );
		vec3 cases = vec3(
			x * x / ( 2.0 * a * ( 1.0 - a ) ),
			( x - 0.5 * a ) / ( 1.0 - a ),
			1.0 - ( ( 1.0 - x ) * ( 1.0 - x ) / ( 2.0 * a * ( 1.0 - a ) ) )
		);
		float threshold = ( x < ( 1.0 - a ) )
			? ( ( x < a ) ? cases.x : cases.y )
			: cases.z;
		return clamp( threshold , 1.0e-6, 1.0 );
	}
#endif`,alphamap_fragment:`#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, vAlphaMapUv ).g;
#endif`,alphamap_pars_fragment:`#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,alphatest_fragment:`#ifdef USE_ALPHATEST
	#ifdef ALPHA_TO_COVERAGE
	diffuseColor.a = smoothstep( alphaTest, alphaTest + fwidth( diffuseColor.a ), diffuseColor.a );
	if ( diffuseColor.a == 0.0 ) discard;
	#else
	if ( diffuseColor.a < alphaTest ) discard;
	#endif
#endif`,alphatest_pars_fragment:`#ifdef USE_ALPHATEST
	uniform float alphaTest;
#endif`,aomap_fragment:`#ifdef USE_AOMAP
	float ambientOcclusion = ( texture2D( aoMap, vAoMapUv ).r - 1.0 ) * aoMapIntensity + 1.0;
	reflectedLight.indirectDiffuse *= ambientOcclusion;
	#if defined( USE_CLEARCOAT ) 
		clearcoatSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_SHEEN ) 
		sheenSpecularIndirect *= ambientOcclusion;
	#endif
	#if defined( USE_ENVMAP ) && defined( STANDARD )
		float dotNV = saturate( dot( geometryNormal, geometryViewDir ) );
		reflectedLight.indirectSpecular *= computeSpecularOcclusion( dotNV, ambientOcclusion, material.roughness );
	#endif
#endif`,aomap_pars_fragment:`#ifdef USE_AOMAP
	uniform sampler2D aoMap;
	uniform float aoMapIntensity;
#endif`,batching_pars_vertex:`#ifdef USE_BATCHING
	#if ! defined( GL_ANGLE_multi_draw )
	#define gl_DrawID _gl_DrawID
	uniform int _gl_DrawID;
	#endif
	uniform highp sampler2D batchingTexture;
	uniform highp usampler2D batchingIdTexture;
	mat4 getBatchingMatrix( const in float i ) {
		int size = textureSize( batchingTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( batchingTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( batchingTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( batchingTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( batchingTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
	float getIndirectIndex( const in int i ) {
		int size = textureSize( batchingIdTexture, 0 ).x;
		int x = i % size;
		int y = i / size;
		return float( texelFetch( batchingIdTexture, ivec2( x, y ), 0 ).r );
	}
#endif
#ifdef USE_BATCHING_COLOR
	uniform sampler2D batchingColorTexture;
	vec4 getBatchingColor( const in float i ) {
		int size = textureSize( batchingColorTexture, 0 ).x;
		int j = int( i );
		int x = j % size;
		int y = j / size;
		return texelFetch( batchingColorTexture, ivec2( x, y ), 0 );
	}
#endif`,batching_vertex:`#ifdef USE_BATCHING
	mat4 batchingMatrix = getBatchingMatrix( getIndirectIndex( gl_DrawID ) );
#endif`,begin_vertex:`vec3 transformed = vec3( position );
#ifdef USE_ALPHAHASH
	vPosition = vec3( position );
#endif`,beginnormal_vertex:`vec3 objectNormal = vec3( normal );
#ifdef USE_TANGENT
	vec3 objectTangent = vec3( tangent.xyz );
#endif`,bsdfs:`float G_BlinnPhong_Implicit( ) {
	return 0.25;
}
float D_BlinnPhong( const in float shininess, const in float dotNH ) {
	return RECIPROCAL_PI * ( shininess * 0.5 + 1.0 ) * pow( dotNH, shininess );
}
vec3 BRDF_BlinnPhong( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in vec3 specularColor, const in float shininess ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( specularColor, 1.0, dotVH );
	float G = G_BlinnPhong_Implicit( );
	float D = D_BlinnPhong( shininess, dotNH );
	return F * ( G * D );
} // validated`,iridescence_fragment:`#ifdef USE_IRIDESCENCE
	const mat3 XYZ_TO_REC709 = mat3(
		 3.2404542, -0.9692660,  0.0556434,
		-1.5371385,  1.8760108, -0.2040259,
		-0.4985314,  0.0415560,  1.0572252
	);
	vec3 Fresnel0ToIor( vec3 fresnel0 ) {
		vec3 sqrtF0 = sqrt( fresnel0 );
		return ( vec3( 1.0 ) + sqrtF0 ) / ( vec3( 1.0 ) - sqrtF0 );
	}
	vec3 IorToFresnel0( vec3 transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - vec3( incidentIor ) ) / ( transmittedIor + vec3( incidentIor ) ) );
	}
	float IorToFresnel0( float transmittedIor, float incidentIor ) {
		return pow2( ( transmittedIor - incidentIor ) / ( transmittedIor + incidentIor ));
	}
	vec3 evalSensitivity( float OPD, vec3 shift ) {
		float phase = 2.0 * PI * OPD * 1.0e-9;
		vec3 val = vec3( 5.4856e-13, 4.4201e-13, 5.2481e-13 );
		vec3 pos = vec3( 1.6810e+06, 1.7953e+06, 2.2084e+06 );
		vec3 var = vec3( 4.3278e+09, 9.3046e+09, 6.6121e+09 );
		vec3 xyz = val * sqrt( 2.0 * PI * var ) * cos( pos * phase + shift ) * exp( - pow2( phase ) * var );
		xyz.x += 9.7470e-14 * sqrt( 2.0 * PI * 4.5282e+09 ) * cos( 2.2399e+06 * phase + shift[ 0 ] ) * exp( - 4.5282e+09 * pow2( phase ) );
		xyz /= 1.0685e-7;
		vec3 rgb = XYZ_TO_REC709 * xyz;
		return rgb;
	}
	vec3 evalIridescence( float outsideIOR, float eta2, float cosTheta1, float thinFilmThickness, vec3 baseF0 ) {
		vec3 I;
		float iridescenceIOR = mix( outsideIOR, eta2, smoothstep( 0.0, 0.03, thinFilmThickness ) );
		float sinTheta2Sq = pow2( outsideIOR / iridescenceIOR ) * ( 1.0 - pow2( cosTheta1 ) );
		float cosTheta2Sq = 1.0 - sinTheta2Sq;
		if ( cosTheta2Sq < 0.0 ) {
			return vec3( 1.0 );
		}
		float cosTheta2 = sqrt( cosTheta2Sq );
		float R0 = IorToFresnel0( iridescenceIOR, outsideIOR );
		float R12 = F_Schlick( R0, 1.0, cosTheta1 );
		float T121 = 1.0 - R12;
		float phi12 = 0.0;
		if ( iridescenceIOR < outsideIOR ) phi12 = PI;
		float phi21 = PI - phi12;
		vec3 baseIOR = Fresnel0ToIor( clamp( baseF0, 0.0, 0.9999 ) );		vec3 R1 = IorToFresnel0( baseIOR, iridescenceIOR );
		vec3 R23 = F_Schlick( R1, 1.0, cosTheta2 );
		vec3 phi23 = vec3( 0.0 );
		if ( baseIOR[ 0 ] < iridescenceIOR ) phi23[ 0 ] = PI;
		if ( baseIOR[ 1 ] < iridescenceIOR ) phi23[ 1 ] = PI;
		if ( baseIOR[ 2 ] < iridescenceIOR ) phi23[ 2 ] = PI;
		float OPD = 2.0 * iridescenceIOR * thinFilmThickness * cosTheta2;
		vec3 phi = vec3( phi21 ) + phi23;
		vec3 R123 = clamp( R12 * R23, 1e-5, 0.9999 );
		vec3 r123 = sqrt( R123 );
		vec3 Rs = pow2( T121 ) * R23 / ( vec3( 1.0 ) - R123 );
		vec3 C0 = R12 + Rs;
		I = C0;
		vec3 Cm = Rs - T121;
		for ( int m = 1; m <= 2; ++ m ) {
			Cm *= r123;
			vec3 Sm = 2.0 * evalSensitivity( float( m ) * OPD, float( m ) * phi );
			I += Cm * Sm;
		}
		return max( I, vec3( 0.0 ) );
	}
#endif`,bumpmap_pars_fragment:`#ifdef USE_BUMPMAP
	uniform sampler2D bumpMap;
	uniform float bumpScale;
	vec2 dHdxy_fwd() {
		vec2 dSTdx = dFdx( vBumpMapUv );
		vec2 dSTdy = dFdy( vBumpMapUv );
		float Hll = bumpScale * texture2D( bumpMap, vBumpMapUv ).x;
		float dBx = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdx ).x - Hll;
		float dBy = bumpScale * texture2D( bumpMap, vBumpMapUv + dSTdy ).x - Hll;
		return vec2( dBx, dBy );
	}
	vec3 perturbNormalArb( vec3 surf_pos, vec3 surf_norm, vec2 dHdxy, float faceDirection ) {
		vec3 vSigmaX = normalize( dFdx( surf_pos.xyz ) );
		vec3 vSigmaY = normalize( dFdy( surf_pos.xyz ) );
		vec3 vN = surf_norm;
		vec3 R1 = cross( vSigmaY, vN );
		vec3 R2 = cross( vN, vSigmaX );
		float fDet = dot( vSigmaX, R1 ) * faceDirection;
		vec3 vGrad = sign( fDet ) * ( dHdxy.x * R1 + dHdxy.y * R2 );
		return normalize( abs( fDet ) * surf_norm - vGrad );
	}
#endif`,clipping_planes_fragment:`#if NUM_CLIPPING_PLANES > 0
	vec4 plane;
	#ifdef ALPHA_TO_COVERAGE
		float distanceToPlane, distanceGradient;
		float clipOpacity = 1.0;
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
			distanceGradient = fwidth( distanceToPlane ) / 2.0;
			clipOpacity *= smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			if ( clipOpacity == 0.0 ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			float unionClipOpacity = 1.0;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				distanceToPlane = - dot( vClipPosition, plane.xyz ) + plane.w;
				distanceGradient = fwidth( distanceToPlane ) / 2.0;
				unionClipOpacity *= 1.0 - smoothstep( - distanceGradient, distanceGradient, distanceToPlane );
			}
			#pragma unroll_loop_end
			clipOpacity *= 1.0 - unionClipOpacity;
		#endif
		diffuseColor.a *= clipOpacity;
		if ( diffuseColor.a == 0.0 ) discard;
	#else
		#pragma unroll_loop_start
		for ( int i = 0; i < UNION_CLIPPING_PLANES; i ++ ) {
			plane = clippingPlanes[ i ];
			if ( dot( vClipPosition, plane.xyz ) > plane.w ) discard;
		}
		#pragma unroll_loop_end
		#if UNION_CLIPPING_PLANES < NUM_CLIPPING_PLANES
			bool clipped = true;
			#pragma unroll_loop_start
			for ( int i = UNION_CLIPPING_PLANES; i < NUM_CLIPPING_PLANES; i ++ ) {
				plane = clippingPlanes[ i ];
				clipped = ( dot( vClipPosition, plane.xyz ) > plane.w ) && clipped;
			}
			#pragma unroll_loop_end
			if ( clipped ) discard;
		#endif
	#endif
#endif`,clipping_planes_pars_fragment:`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
	uniform vec4 clippingPlanes[ NUM_CLIPPING_PLANES ];
#endif`,clipping_planes_pars_vertex:`#if NUM_CLIPPING_PLANES > 0
	varying vec3 vClipPosition;
#endif`,clipping_planes_vertex:`#if NUM_CLIPPING_PLANES > 0
	vClipPosition = - mvPosition.xyz;
#endif`,color_fragment:`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	diffuseColor *= vColor;
#endif`,color_pars_fragment:`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
	varying vec4 vColor;
#endif`,color_pars_vertex:`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	varying vec4 vColor;
#endif`,color_vertex:`#if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) || defined( USE_INSTANCING_COLOR ) || defined( USE_BATCHING_COLOR )
	vColor = vec4( 1.0 );
#endif
#ifdef USE_COLOR_ALPHA
	vColor *= color;
#elif defined( USE_COLOR )
	vColor.rgb *= color;
#endif
#ifdef USE_INSTANCING_COLOR
	vColor.rgb *= instanceColor.rgb;
#endif
#ifdef USE_BATCHING_COLOR
	vColor *= getBatchingColor( getIndirectIndex( gl_DrawID ) );
#endif`,common:`#define PI 3.141592653589793
#define PI2 6.283185307179586
#define PI_HALF 1.5707963267948966
#define RECIPROCAL_PI 0.3183098861837907
#define RECIPROCAL_PI2 0.15915494309189535
#define EPSILON 1e-6
#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
#define whiteComplement( a ) ( 1.0 - saturate( a ) )
float pow2( const in float x ) { return x*x; }
vec3 pow2( const in vec3 x ) { return x*x; }
float pow3( const in float x ) { return x*x*x; }
float pow4( const in float x ) { float x2 = x*x; return x2*x2; }
float max3( const in vec3 v ) { return max( max( v.x, v.y ), v.z ); }
float average( const in vec3 v ) { return dot( v, vec3( 0.3333333 ) ); }
highp float rand( const in vec2 uv ) {
	const highp float a = 12.9898, b = 78.233, c = 43758.5453;
	highp float dt = dot( uv.xy, vec2( a,b ) ), sn = mod( dt, PI );
	return fract( sin( sn ) * c );
}
#ifdef HIGH_PRECISION
	float precisionSafeLength( vec3 v ) { return length( v ); }
#else
	float precisionSafeLength( vec3 v ) {
		float maxComponent = max3( abs( v ) );
		return length( v / maxComponent ) * maxComponent;
	}
#endif
struct IncidentLight {
	vec3 color;
	vec3 direction;
	bool visible;
};
struct ReflectedLight {
	vec3 directDiffuse;
	vec3 directSpecular;
	vec3 indirectDiffuse;
	vec3 indirectSpecular;
};
#ifdef USE_ALPHAHASH
	varying vec3 vPosition;
#endif
vec3 transformDirection( in vec3 dir, in mat4 matrix ) {
	return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );
}
#define inverseTransformDirection transformDirectionByInverseViewMatrix
vec3 transformNormalByInverseViewMatrix( in vec3 normal, in mat4 viewMatrix ) {
	return normalize( ( vec4( normal, 0.0 ) * viewMatrix ).xyz );
}
vec3 transformDirectionByInverseViewMatrix( in vec3 dir, in mat4 viewMatrix ) {
	return normalize( ( vec4( dir, 0.0 ) * viewMatrix ).xyz );
}
bool isPerspectiveMatrix( mat4 m ) {
	return m[ 2 ][ 3 ] == - 1.0;
}
vec2 equirectUv( in vec3 dir ) {
	float u = atan( dir.z, dir.x ) * RECIPROCAL_PI2 + 0.5;
	float v = asin( clamp( dir.y, - 1.0, 1.0 ) ) * RECIPROCAL_PI + 0.5;
	return vec2( u, v );
}
vec3 BRDF_Lambert( const in vec3 diffuseColor ) {
	return RECIPROCAL_PI * diffuseColor;
}
vec3 F_Schlick( const in vec3 f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
}
float F_Schlick( const in float f0, const in float f90, const in float dotVH ) {
	float fresnel = exp2( ( - 5.55473 * dotVH - 6.98316 ) * dotVH );
	return f0 * ( 1.0 - fresnel ) + ( f90 * fresnel );
} // validated`,cube_uv_reflection_fragment:`#ifdef ENVMAP_TYPE_CUBE_UV
	#define cubeUV_minMipLevel 4.0
	#define cubeUV_minTileSize 16.0
	float getFace( vec3 direction ) {
		vec3 absDirection = abs( direction );
		float face = - 1.0;
		if ( absDirection.x > absDirection.z ) {
			if ( absDirection.x > absDirection.y )
				face = direction.x > 0.0 ? 0.0 : 3.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		} else {
			if ( absDirection.z > absDirection.y )
				face = direction.z > 0.0 ? 2.0 : 5.0;
			else
				face = direction.y > 0.0 ? 1.0 : 4.0;
		}
		return face;
	}
	vec2 getUV( vec3 direction, float face ) {
		vec2 uv;
		if ( face == 0.0 ) {
			uv = vec2( direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 1.0 ) {
			uv = vec2( - direction.x, - direction.z ) / abs( direction.y );
		} else if ( face == 2.0 ) {
			uv = vec2( - direction.x, direction.y ) / abs( direction.z );
		} else if ( face == 3.0 ) {
			uv = vec2( - direction.z, direction.y ) / abs( direction.x );
		} else if ( face == 4.0 ) {
			uv = vec2( - direction.x, direction.z ) / abs( direction.y );
		} else {
			uv = vec2( direction.x, direction.y ) / abs( direction.z );
		}
		return 0.5 * ( uv + 1.0 );
	}
	vec3 bilinearCubeUV( sampler2D envMap, vec3 direction, float mipInt ) {
		float face = getFace( direction );
		float filterInt = max( cubeUV_minMipLevel - mipInt, 0.0 );
		mipInt = max( mipInt, cubeUV_minMipLevel );
		float faceSize = exp2( mipInt );
		highp vec2 uv = getUV( direction, face ) * ( faceSize - 2.0 ) + 1.0;
		if ( face > 2.0 ) {
			uv.y += faceSize;
			face -= 3.0;
		}
		uv.x += face * faceSize;
		uv.x += filterInt * 3.0 * cubeUV_minTileSize;
		uv.y += 4.0 * ( exp2( CUBEUV_MAX_MIP ) - faceSize );
		uv.x *= CUBEUV_TEXEL_WIDTH;
		uv.y *= CUBEUV_TEXEL_HEIGHT;
		#ifdef texture2DGradEXT
			return texture2DGradEXT( envMap, uv, vec2( 0.0 ), vec2( 0.0 ) ).rgb;
		#else
			return texture2D( envMap, uv ).rgb;
		#endif
	}
	#define cubeUV_r0 1.0
	#define cubeUV_m0 - 2.0
	#define cubeUV_r1 0.8
	#define cubeUV_m1 - 1.0
	#define cubeUV_r4 0.4
	#define cubeUV_m4 2.0
	#define cubeUV_r5 0.305
	#define cubeUV_m5 3.0
	#define cubeUV_r6 0.21
	#define cubeUV_m6 4.0
	float roughnessToMip( float roughness ) {
		float mip = 0.0;
		if ( roughness >= cubeUV_r1 ) {
			mip = ( cubeUV_r0 - roughness ) * ( cubeUV_m1 - cubeUV_m0 ) / ( cubeUV_r0 - cubeUV_r1 ) + cubeUV_m0;
		} else if ( roughness >= cubeUV_r4 ) {
			mip = ( cubeUV_r1 - roughness ) * ( cubeUV_m4 - cubeUV_m1 ) / ( cubeUV_r1 - cubeUV_r4 ) + cubeUV_m1;
		} else if ( roughness >= cubeUV_r5 ) {
			mip = ( cubeUV_r4 - roughness ) * ( cubeUV_m5 - cubeUV_m4 ) / ( cubeUV_r4 - cubeUV_r5 ) + cubeUV_m4;
		} else if ( roughness >= cubeUV_r6 ) {
			mip = ( cubeUV_r5 - roughness ) * ( cubeUV_m6 - cubeUV_m5 ) / ( cubeUV_r5 - cubeUV_r6 ) + cubeUV_m5;
		} else {
			mip = - 2.0 * log2( 1.16 * roughness );		}
		return mip;
	}
	vec4 textureCubeUV( sampler2D envMap, vec3 sampleDir, float roughness ) {
		float mip = clamp( roughnessToMip( roughness ), cubeUV_m0, CUBEUV_MAX_MIP );
		float mipF = fract( mip );
		float mipInt = floor( mip );
		vec3 color0 = bilinearCubeUV( envMap, sampleDir, mipInt );
		if ( mipF == 0.0 ) {
			return vec4( color0, 1.0 );
		} else {
			vec3 color1 = bilinearCubeUV( envMap, sampleDir, mipInt + 1.0 );
			return vec4( mix( color0, color1, mipF ), 1.0 );
		}
	}
#endif`,defaultnormal_vertex:`vec3 transformedNormal = objectNormal;
#ifdef USE_TANGENT
	vec3 transformedTangent = objectTangent;
#endif
#ifdef USE_BATCHING
	mat3 bm = mat3( batchingMatrix );
	transformedNormal /= vec3( dot( bm[ 0 ], bm[ 0 ] ), dot( bm[ 1 ], bm[ 1 ] ), dot( bm[ 2 ], bm[ 2 ] ) );
	transformedNormal = bm * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = bm * transformedTangent;
	#endif
#endif
#ifdef USE_INSTANCING
	mat3 im = mat3( instanceMatrix );
	transformedNormal /= vec3( dot( im[ 0 ], im[ 0 ] ), dot( im[ 1 ], im[ 1 ] ), dot( im[ 2 ], im[ 2 ] ) );
	transformedNormal = im * transformedNormal;
	#ifdef USE_TANGENT
		transformedTangent = im * transformedTangent;
	#endif
#endif
transformedNormal = normalMatrix * transformedNormal;
#ifdef FLIP_SIDED
	transformedNormal = - transformedNormal;
#endif
#ifdef USE_TANGENT
	transformedTangent = ( modelViewMatrix * vec4( transformedTangent, 0.0 ) ).xyz;
#endif`,displacementmap_pars_vertex:`#ifdef USE_DISPLACEMENTMAP
	uniform sampler2D displacementMap;
	uniform float displacementScale;
	uniform float displacementBias;
#endif`,displacementmap_vertex:`#ifdef USE_DISPLACEMENTMAP
	transformed += normalize( objectNormal ) * ( texture2D( displacementMap, vDisplacementMapUv ).x * displacementScale + displacementBias );
#endif`,emissivemap_fragment:`#ifdef USE_EMISSIVEMAP
	vec4 emissiveColor = texture2D( emissiveMap, vEmissiveMapUv );
	#ifdef DECODE_VIDEO_TEXTURE_EMISSIVE
		emissiveColor = sRGBTransferEOTF( emissiveColor );
	#endif
	totalEmissiveRadiance *= emissiveColor.rgb;
#endif`,emissivemap_pars_fragment:`#ifdef USE_EMISSIVEMAP
	uniform sampler2D emissiveMap;
#endif`,colorspace_fragment:`gl_FragColor = linearToOutputTexel( gl_FragColor );`,colorspace_pars_fragment:`vec4 LinearTransferOETF( in vec4 value ) {
	return value;
}
vec4 sRGBTransferEOTF( in vec4 value ) {
	return vec4( mix( pow( value.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), value.rgb * 0.0773993808, vec3( lessThanEqual( value.rgb, vec3( 0.04045 ) ) ) ), value.a );
}
vec4 sRGBTransferOETF( in vec4 value ) {
	return vec4( mix( pow( value.rgb, vec3( 0.41666 ) ) * 1.055 - vec3( 0.055 ), value.rgb * 12.92, vec3( lessThanEqual( value.rgb, vec3( 0.0031308 ) ) ) ), value.a );
}`,envmap_fragment:`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vec3 cameraToFrag;
		if ( isOrthographic ) {
			cameraToFrag = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToFrag = normalize( vWorldPosition - cameraPosition );
		}
		vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vec3 reflectVec = reflect( cameraToFrag, worldNormal );
		#else
			vec3 reflectVec = refract( cameraToFrag, worldNormal, refractionRatio );
		#endif
	#else
		vec3 reflectVec = vReflect;
	#endif
	#ifdef ENVMAP_TYPE_CUBE
		vec4 envColor = textureCube( envMap, envMapRotation * reflectVec );
		#ifdef ENVMAP_BLENDING_MULTIPLY
			outgoingLight = mix( outgoingLight, outgoingLight * envColor.xyz, specularStrength * reflectivity );
		#elif defined( ENVMAP_BLENDING_MIX )
			outgoingLight = mix( outgoingLight, envColor.xyz, specularStrength * reflectivity );
		#elif defined( ENVMAP_BLENDING_ADD )
			outgoingLight += envColor.xyz * specularStrength * reflectivity;
		#endif
	#endif
#endif`,envmap_common_pars_fragment:`#ifdef USE_ENVMAP
	uniform float envMapIntensity;
	uniform mat3 envMapRotation;
	#ifdef ENVMAP_TYPE_CUBE
		uniform samplerCube envMap;
	#else
		uniform sampler2D envMap;
	#endif
#endif`,envmap_pars_fragment:`#ifdef USE_ENVMAP
	uniform float reflectivity;
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		varying vec3 vWorldPosition;
		uniform float refractionRatio;
	#else
		varying vec3 vReflect;
	#endif
#endif`,envmap_pars_vertex:`#ifdef USE_ENVMAP
	#if defined( USE_BUMPMAP ) || defined( USE_NORMALMAP ) || defined( PHONG ) || defined( LAMBERT )
		#define ENV_WORLDPOS
	#endif
	#ifdef ENV_WORLDPOS
		
		varying vec3 vWorldPosition;
	#else
		varying vec3 vReflect;
		uniform float refractionRatio;
	#endif
#endif`,envmap_physical_pars_fragment:`#ifdef USE_ENVMAP
	vec3 getIBLIrradiance( const in vec3 normal ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, envMapRotation * worldNormal, 1.0 );
			return PI * envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	vec3 getIBLRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness ) {
		#ifdef ENVMAP_TYPE_CUBE_UV
			vec3 reflectVec = reflect( - viewDir, normal );
			reflectVec = normalize( mix( reflectVec, normal, pow4( roughness ) ) );
			reflectVec = transformDirectionByInverseViewMatrix( reflectVec, viewMatrix );
			vec4 envMapColor = textureCubeUV( envMap, envMapRotation * reflectVec, roughness );
			return envMapColor.rgb * envMapIntensity;
		#else
			return vec3( 0.0 );
		#endif
	}
	#ifdef USE_ANISOTROPY
		vec3 getIBLAnisotropyRadiance( const in vec3 viewDir, const in vec3 normal, const in float roughness, const in vec3 bitangent, const in float anisotropy ) {
			#ifdef ENVMAP_TYPE_CUBE_UV
				vec3 bentNormal = cross( bitangent, viewDir );
				bentNormal = normalize( cross( bentNormal, bitangent ) );
				bentNormal = normalize( mix( bentNormal, normal, pow2( pow2( 1.0 - anisotropy * ( 1.0 - roughness ) ) ) ) );
				return getIBLRadiance( viewDir, bentNormal, roughness );
			#else
				return vec3( 0.0 );
			#endif
		}
	#endif
#endif`,envmap_vertex:`#ifdef USE_ENVMAP
	#ifdef ENV_WORLDPOS
		vWorldPosition = worldPosition.xyz;
	#else
		vec3 cameraToVertex;
		if ( isOrthographic ) {
			cameraToVertex = normalize( vec3( - viewMatrix[ 0 ][ 2 ], - viewMatrix[ 1 ][ 2 ], - viewMatrix[ 2 ][ 2 ] ) );
		} else {
			cameraToVertex = normalize( worldPosition.xyz - cameraPosition );
		}
		vec3 worldNormal = transformNormalByInverseViewMatrix( transformedNormal, viewMatrix );
		#ifdef ENVMAP_MODE_REFLECTION
			vReflect = reflect( cameraToVertex, worldNormal );
		#else
			vReflect = refract( cameraToVertex, worldNormal, refractionRatio );
		#endif
	#endif
#endif`,fog_vertex:`#ifdef USE_FOG
	vFogDepth = - mvPosition.z;
#endif`,fog_pars_vertex:`#ifdef USE_FOG
	varying float vFogDepth;
#endif`,fog_fragment:`#ifdef USE_FOG
	#ifdef FOG_EXP2
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
	#else
		float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
	#endif
	gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`,fog_pars_fragment:`#ifdef USE_FOG
	uniform vec3 fogColor;
	varying float vFogDepth;
	#ifdef FOG_EXP2
		uniform float fogDensity;
	#else
		uniform float fogNear;
		uniform float fogFar;
	#endif
#endif`,gradientmap_pars_fragment:`#ifdef USE_GRADIENTMAP
	uniform sampler2D gradientMap;
#endif
vec3 getGradientIrradiance( vec3 normal, vec3 lightDirection ) {
	float dotNL = dot( normal, lightDirection );
	vec2 coord = vec2( dotNL * 0.5 + 0.5, 0.0 );
	#ifdef USE_GRADIENTMAP
		return vec3( texture2D( gradientMap, coord ).r );
	#else
		vec2 fw = fwidth( coord ) * 0.5;
		return mix( vec3( 0.7 ), vec3( 1.0 ), smoothstep( 0.7 - fw.x, 0.7 + fw.x, coord.x ) );
	#endif
}`,lightmap_pars_fragment:`#ifdef USE_LIGHTMAP
	uniform sampler2D lightMap;
	uniform float lightMapIntensity;
#endif`,lights_lambert_fragment:`LambertMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularStrength = specularStrength;`,lights_lambert_pars_fragment:`varying vec3 vViewPosition;
struct LambertMaterial {
	vec3 diffuseColor;
	float specularStrength;
};
void RE_Direct_Lambert( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Lambert( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in LambertMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Lambert
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Lambert`,lights_pars_begin:`uniform bool receiveShadow;
uniform vec3 ambientLightColor;
#if defined( USE_LIGHT_PROBES )
	uniform vec3 lightProbe[ 9 ];
#endif
vec3 shGetIrradianceAt( in vec3 normal, in vec3 shCoefficients[ 9 ] ) {
	float x = normal.x, y = normal.y, z = normal.z;
	vec3 result = shCoefficients[ 0 ] * 0.886227;
	result += shCoefficients[ 1 ] * 2.0 * 0.511664 * y;
	result += shCoefficients[ 2 ] * 2.0 * 0.511664 * z;
	result += shCoefficients[ 3 ] * 2.0 * 0.511664 * x;
	result += shCoefficients[ 4 ] * 2.0 * 0.429043 * x * y;
	result += shCoefficients[ 5 ] * 2.0 * 0.429043 * y * z;
	result += shCoefficients[ 6 ] * ( 0.743125 * z * z - 0.247708 );
	result += shCoefficients[ 7 ] * 2.0 * 0.429043 * x * z;
	result += shCoefficients[ 8 ] * 0.429043 * ( x * x - y * y );
	return result;
}
vec3 getLightProbeIrradiance( const in vec3 lightProbe[ 9 ], const in vec3 normal ) {
	vec3 worldNormal = transformNormalByInverseViewMatrix( normal, viewMatrix );
	vec3 irradiance = shGetIrradianceAt( worldNormal, lightProbe );
	return irradiance;
}
vec3 getAmbientLightIrradiance( const in vec3 ambientLightColor ) {
	vec3 irradiance = ambientLightColor;
	return irradiance;
}
float getDistanceAttenuation( const in float lightDistance, const in float cutoffDistance, const in float decayExponent ) {
	float distanceFalloff = 1.0 / max( pow( lightDistance, decayExponent ), 0.01 );
	if ( cutoffDistance > 0.0 ) {
		distanceFalloff *= pow2( saturate( 1.0 - pow4( lightDistance / cutoffDistance ) ) );
	}
	return distanceFalloff;
}
float getSpotAttenuation( const in float coneCosine, const in float penumbraCosine, const in float angleCosine ) {
	return smoothstep( coneCosine, penumbraCosine, angleCosine );
}
#if NUM_DIR_LIGHTS > 0
	struct DirectionalLight {
		vec3 direction;
		vec3 color;
	};
	uniform DirectionalLight directionalLights[ NUM_DIR_LIGHTS ];
	void getDirectionalLightInfo( const in DirectionalLight directionalLight, out IncidentLight light ) {
		light.color = directionalLight.color;
		light.direction = directionalLight.direction;
		light.visible = true;
	}
#endif
#if NUM_POINT_LIGHTS > 0
	struct PointLight {
		vec3 position;
		vec3 color;
		float distance;
		float decay;
	};
	uniform PointLight pointLights[ NUM_POINT_LIGHTS ];
	void getPointLightInfo( const in PointLight pointLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = pointLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float lightDistance = length( lVector );
		light.color = pointLight.color;
		light.color *= getDistanceAttenuation( lightDistance, pointLight.distance, pointLight.decay );
		light.visible = ( light.color != vec3( 0.0 ) );
	}
#endif
#if NUM_SPOT_LIGHTS > 0
	struct SpotLight {
		vec3 position;
		vec3 direction;
		vec3 color;
		float distance;
		float decay;
		float coneCos;
		float penumbraCos;
	};
	uniform SpotLight spotLights[ NUM_SPOT_LIGHTS ];
	void getSpotLightInfo( const in SpotLight spotLight, const in vec3 geometryPosition, out IncidentLight light ) {
		vec3 lVector = spotLight.position - geometryPosition;
		light.direction = normalize( lVector );
		float angleCos = dot( light.direction, spotLight.direction );
		float spotAttenuation = getSpotAttenuation( spotLight.coneCos, spotLight.penumbraCos, angleCos );
		if ( spotAttenuation > 0.0 ) {
			float lightDistance = length( lVector );
			light.color = spotLight.color * spotAttenuation;
			light.color *= getDistanceAttenuation( lightDistance, spotLight.distance, spotLight.decay );
			light.visible = ( light.color != vec3( 0.0 ) );
		} else {
			light.color = vec3( 0.0 );
			light.visible = false;
		}
	}
#endif
#if NUM_RECT_AREA_LIGHTS > 0
	struct RectAreaLight {
		vec3 color;
		vec3 position;
		vec3 halfWidth;
		vec3 halfHeight;
	};
	uniform sampler2D ltc_1;	uniform sampler2D ltc_2;
	uniform RectAreaLight rectAreaLights[ NUM_RECT_AREA_LIGHTS ];
#endif
#if NUM_HEMI_LIGHTS > 0
	struct HemisphereLight {
		vec3 direction;
		vec3 skyColor;
		vec3 groundColor;
	};
	uniform HemisphereLight hemisphereLights[ NUM_HEMI_LIGHTS ];
	vec3 getHemisphereLightIrradiance( const in HemisphereLight hemiLight, const in vec3 normal ) {
		float dotNL = dot( normal, hemiLight.direction );
		float hemiDiffuseWeight = 0.5 * dotNL + 0.5;
		vec3 irradiance = mix( hemiLight.groundColor, hemiLight.skyColor, hemiDiffuseWeight );
		return irradiance;
	}
#endif
#include <lightprobes_pars_fragment>`,lights_toon_fragment:`ToonMaterial material;
material.diffuseColor = diffuseColor.rgb;`,lights_toon_pars_fragment:`varying vec3 vViewPosition;
struct ToonMaterial {
	vec3 diffuseColor;
};
void RE_Direct_Toon( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 irradiance = getGradientIrradiance( geometryNormal, directLight.direction ) * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
void RE_IndirectDiffuse_Toon( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in ToonMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_Toon
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Toon`,lights_phong_fragment:`BlinnPhongMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.specularColor = specular;
material.specularShininess = shininess;
material.specularStrength = specularStrength;`,lights_phong_pars_fragment:`varying vec3 vViewPosition;
struct BlinnPhongMaterial {
	vec3 diffuseColor;
	vec3 specularColor;
	float specularShininess;
	float specularStrength;
};
void RE_Direct_BlinnPhong( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
	reflectedLight.directSpecular += irradiance * BRDF_BlinnPhong( directLight.direction, geometryViewDir, geometryNormal, material.specularColor, material.specularShininess ) * material.specularStrength;
}
void RE_IndirectDiffuse_BlinnPhong( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in BlinnPhongMaterial material, inout ReflectedLight reflectedLight ) {
	reflectedLight.indirectDiffuse += irradiance * BRDF_Lambert( material.diffuseColor );
}
#define RE_Direct				RE_Direct_BlinnPhong
#define RE_IndirectDiffuse		RE_IndirectDiffuse_BlinnPhong`,lights_physical_fragment:`PhysicalMaterial material;
material.diffuseColor = diffuseColor.rgb;
material.diffuseContribution = diffuseColor.rgb * ( 1.0 - metalnessFactor );
material.metalness = metalnessFactor;
vec3 dxy = max( abs( dFdx( nonPerturbedNormal ) ), abs( dFdy( nonPerturbedNormal ) ) );
float geometryRoughness = max( max( dxy.x, dxy.y ), dxy.z );
material.roughness = max( roughnessFactor, 0.0525 );material.roughness += geometryRoughness;
material.roughness = min( material.roughness, 1.0 );
#ifdef IOR
	material.ior = ior;
	#ifdef USE_SPECULAR
		float specularIntensityFactor = specularIntensity;
		vec3 specularColorFactor = specularColor;
		#ifdef USE_SPECULAR_COLORMAP
			specularColorFactor *= texture2D( specularColorMap, vSpecularColorMapUv ).rgb;
		#endif
		#ifdef USE_SPECULAR_INTENSITYMAP
			specularIntensityFactor *= texture2D( specularIntensityMap, vSpecularIntensityMapUv ).a;
		#endif
		material.specularF90 = mix( specularIntensityFactor, 1.0, metalnessFactor );
	#else
		float specularIntensityFactor = 1.0;
		vec3 specularColorFactor = vec3( 1.0 );
		material.specularF90 = 1.0;
	#endif
	material.specularColor = min( pow2( ( material.ior - 1.0 ) / ( material.ior + 1.0 ) ) * specularColorFactor, vec3( 1.0 ) ) * specularIntensityFactor;
	material.specularColorBlended = mix( material.specularColor, diffuseColor.rgb, metalnessFactor );
#else
	material.specularColor = vec3( 0.04 );
	material.specularColorBlended = mix( material.specularColor, diffuseColor.rgb, metalnessFactor );
	material.specularF90 = 1.0;
#endif
#ifdef USE_CLEARCOAT
	material.clearcoat = clearcoat;
	material.clearcoatRoughness = clearcoatRoughness;
	material.clearcoatF0 = vec3( 0.04 );
	material.clearcoatF90 = 1.0;
	#ifdef USE_CLEARCOATMAP
		material.clearcoat *= texture2D( clearcoatMap, vClearcoatMapUv ).x;
	#endif
	#ifdef USE_CLEARCOAT_ROUGHNESSMAP
		material.clearcoatRoughness *= texture2D( clearcoatRoughnessMap, vClearcoatRoughnessMapUv ).y;
	#endif
	material.clearcoat = saturate( material.clearcoat );	material.clearcoatRoughness = max( material.clearcoatRoughness, 0.0525 );
	material.clearcoatRoughness += geometryRoughness;
	material.clearcoatRoughness = min( material.clearcoatRoughness, 1.0 );
#endif
#ifdef USE_DISPERSION
	material.dispersion = dispersion;
#endif
#ifdef USE_IRIDESCENCE
	material.iridescence = iridescence;
	material.iridescenceIOR = iridescenceIOR;
	#ifdef USE_IRIDESCENCEMAP
		material.iridescence *= texture2D( iridescenceMap, vIridescenceMapUv ).r;
	#endif
	#ifdef USE_IRIDESCENCE_THICKNESSMAP
		material.iridescenceThickness = (iridescenceThicknessMaximum - iridescenceThicknessMinimum) * texture2D( iridescenceThicknessMap, vIridescenceThicknessMapUv ).g + iridescenceThicknessMinimum;
	#else
		material.iridescenceThickness = iridescenceThicknessMaximum;
	#endif
#endif
#ifdef USE_SHEEN
	material.sheenColor = sheenColor;
	#ifdef USE_SHEEN_COLORMAP
		material.sheenColor *= texture2D( sheenColorMap, vSheenColorMapUv ).rgb;
	#endif
	material.sheenRoughness = clamp( sheenRoughness, 0.0001, 1.0 );
	#ifdef USE_SHEEN_ROUGHNESSMAP
		material.sheenRoughness *= texture2D( sheenRoughnessMap, vSheenRoughnessMapUv ).a;
	#endif
#endif
#ifdef USE_ANISOTROPY
	#ifdef USE_ANISOTROPYMAP
		mat2 anisotropyMat = mat2( anisotropyVector.x, anisotropyVector.y, - anisotropyVector.y, anisotropyVector.x );
		vec3 anisotropyPolar = texture2D( anisotropyMap, vAnisotropyMapUv ).rgb;
		vec2 anisotropyV = anisotropyMat * normalize( 2.0 * anisotropyPolar.rg - vec2( 1.0 ) ) * anisotropyPolar.b;
	#else
		vec2 anisotropyV = anisotropyVector;
	#endif
	material.anisotropy = length( anisotropyV );
	if( material.anisotropy == 0.0 ) {
		anisotropyV = vec2( 1.0, 0.0 );
	} else {
		anisotropyV /= material.anisotropy;
		material.anisotropy = saturate( material.anisotropy );
	}
	material.alphaT = mix( pow2( material.roughness ), 1.0, pow2( material.anisotropy ) );
	material.anisotropyT = tbn[ 0 ] * anisotropyV.x + tbn[ 1 ] * anisotropyV.y;
	material.anisotropyB = tbn[ 1 ] * anisotropyV.x - tbn[ 0 ] * anisotropyV.y;
#endif`,lights_physical_pars_fragment:`uniform sampler2D dfgLUT;
struct PhysicalMaterial {
	vec3 diffuseColor;
	vec3 diffuseContribution;
	vec3 specularColor;
	vec3 specularColorBlended;
	float roughness;
	float metalness;
	float specularF90;
	float dispersion;
	#ifdef USE_CLEARCOAT
		float clearcoat;
		float clearcoatRoughness;
		vec3 clearcoatF0;
		float clearcoatF90;
	#endif
	#ifdef USE_IRIDESCENCE
		float iridescence;
		float iridescenceIOR;
		float iridescenceThickness;
		vec3 iridescenceFresnel;
		vec3 iridescenceF0;
		vec3 iridescenceFresnelDielectric;
		vec3 iridescenceFresnelMetallic;
	#endif
	#ifdef USE_SHEEN
		vec3 sheenColor;
		float sheenRoughness;
	#endif
	#ifdef IOR
		float ior;
	#endif
	#ifdef USE_TRANSMISSION
		float transmission;
		float transmissionAlpha;
		float thickness;
		float attenuationDistance;
		vec3 attenuationColor;
	#endif
	#ifdef USE_ANISOTROPY
		float anisotropy;
		float alphaT;
		vec3 anisotropyT;
		vec3 anisotropyB;
	#endif
};
vec3 clearcoatSpecularDirect = vec3( 0.0 );
vec3 clearcoatSpecularIndirect = vec3( 0.0 );
vec3 sheenSpecularDirect = vec3( 0.0 );
vec3 sheenSpecularIndirect = vec3(0.0 );
vec3 Schlick_to_F0( const in vec3 f, const in float f90, const in float dotVH ) {
    float x = clamp( 1.0 - dotVH, 0.0, 1.0 );
    float x2 = x * x;
    float x5 = clamp( x * x2 * x2, 0.0, 0.9999 );
    return ( f - vec3( f90 ) * x5 ) / ( 1.0 - x5 );
}
float V_GGX_SmithCorrelated( const in float alpha, const in float dotNL, const in float dotNV ) {
	float a2 = pow2( alpha );
	float gv = dotNL * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNV ) );
	float gl = dotNV * sqrt( a2 + ( 1.0 - a2 ) * pow2( dotNL ) );
	return 0.5 / max( gv + gl, EPSILON );
}
float D_GGX( const in float alpha, const in float dotNH ) {
	float a2 = pow2( alpha );
	float denom = pow2( dotNH ) * ( a2 - 1.0 ) + 1.0;
	return RECIPROCAL_PI * a2 / pow2( denom );
}
#ifdef USE_ANISOTROPY
	float V_GGX_SmithCorrelated_Anisotropic( const in float alphaT, const in float alphaB, const in float dotTV, const in float dotBV, const in float dotTL, const in float dotBL, const in float dotNV, const in float dotNL ) {
		float gv = dotNL * length( vec3( alphaT * dotTV, alphaB * dotBV, dotNV ) );
		float gl = dotNV * length( vec3( alphaT * dotTL, alphaB * dotBL, dotNL ) );
		return 0.5 / max( gv + gl, EPSILON );
	}
	float D_GGX_Anisotropic( const in float alphaT, const in float alphaB, const in float dotNH, const in float dotTH, const in float dotBH ) {
		float a2 = alphaT * alphaB;
		highp vec3 v = vec3( alphaB * dotTH, alphaT * dotBH, a2 * dotNH );
		highp float v2 = dot( v, v );
		float w2 = a2 / v2;
		return RECIPROCAL_PI * a2 * pow2 ( w2 );
	}
#endif
#ifdef USE_CLEARCOAT
	vec3 BRDF_GGX_Clearcoat( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material) {
		vec3 f0 = material.clearcoatF0;
		float f90 = material.clearcoatF90;
		float roughness = material.clearcoatRoughness;
		float alpha = pow2( roughness );
		vec3 halfDir = normalize( lightDir + viewDir );
		float dotNL = saturate( dot( normal, lightDir ) );
		float dotNV = saturate( dot( normal, viewDir ) );
		float dotNH = saturate( dot( normal, halfDir ) );
		float dotVH = saturate( dot( viewDir, halfDir ) );
		vec3 F = F_Schlick( f0, f90, dotVH );
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
		return F * ( V * D );
	}
#endif
vec3 BRDF_GGX( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material ) {
	vec3 f0 = material.specularColorBlended;
	float f90 = material.specularF90;
	float roughness = material.roughness;
	float alpha = pow2( roughness );
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float dotVH = saturate( dot( viewDir, halfDir ) );
	vec3 F = F_Schlick( f0, f90, dotVH );
	#ifdef USE_IRIDESCENCE
		F = mix( F, material.iridescenceFresnel, material.iridescence );
	#endif
	#ifdef USE_ANISOTROPY
		float dotTL = dot( material.anisotropyT, lightDir );
		float dotTV = dot( material.anisotropyT, viewDir );
		float dotTH = dot( material.anisotropyT, halfDir );
		float dotBL = dot( material.anisotropyB, lightDir );
		float dotBV = dot( material.anisotropyB, viewDir );
		float dotBH = dot( material.anisotropyB, halfDir );
		float V = V_GGX_SmithCorrelated_Anisotropic( material.alphaT, alpha, dotTV, dotBV, dotTL, dotBL, dotNV, dotNL );
		float D = D_GGX_Anisotropic( material.alphaT, alpha, dotNH, dotTH, dotBH );
	#else
		float V = V_GGX_SmithCorrelated( alpha, dotNL, dotNV );
		float D = D_GGX( alpha, dotNH );
	#endif
	return F * ( V * D );
}
vec2 LTC_Uv( const in vec3 N, const in vec3 V, const in float roughness ) {
	const float LUT_SIZE = 64.0;
	const float LUT_SCALE = ( LUT_SIZE - 1.0 ) / LUT_SIZE;
	const float LUT_BIAS = 0.5 / LUT_SIZE;
	float dotNV = saturate( dot( N, V ) );
	vec2 uv = vec2( roughness, sqrt( 1.0 - dotNV ) );
	uv = uv * LUT_SCALE + LUT_BIAS;
	return uv;
}
float LTC_ClippedSphereFormFactor( const in vec3 f ) {
	float l = length( f );
	return max( ( l * l + f.z ) / ( l + 1.0 ), 0.0 );
}
vec3 LTC_EdgeVectorFormFactor( const in vec3 v1, const in vec3 v2 ) {
	float x = dot( v1, v2 );
	float y = abs( x );
	float a = 0.8543985 + ( 0.4965155 + 0.0145206 * y ) * y;
	float b = 3.4175940 + ( 4.1616724 + y ) * y;
	float v = a / b;
	float theta_sintheta = ( x > 0.0 ) ? v : 0.5 * inversesqrt( max( 1.0 - x * x, 1e-7 ) ) - v;
	return cross( v1, v2 ) * theta_sintheta;
}
vec3 LTC_Evaluate( const in vec3 N, const in vec3 V, const in vec3 P, const in mat3 mInv, const in vec3 rectCoords[ 4 ] ) {
	vec3 v1 = rectCoords[ 1 ] - rectCoords[ 0 ];
	vec3 v2 = rectCoords[ 3 ] - rectCoords[ 0 ];
	vec3 lightNormal = cross( v1, v2 );
	if( dot( lightNormal, P - rectCoords[ 0 ] ) < 0.0 ) return vec3( 0.0 );
	vec3 T1, T2;
	T1 = normalize( V - N * dot( V, N ) );
	T2 = - cross( N, T1 );
	mat3 mat = mInv * transpose( mat3( T1, T2, N ) );
	vec3 coords[ 4 ];
	coords[ 0 ] = mat * ( rectCoords[ 0 ] - P );
	coords[ 1 ] = mat * ( rectCoords[ 1 ] - P );
	coords[ 2 ] = mat * ( rectCoords[ 2 ] - P );
	coords[ 3 ] = mat * ( rectCoords[ 3 ] - P );
	coords[ 0 ] = normalize( coords[ 0 ] );
	coords[ 1 ] = normalize( coords[ 1 ] );
	coords[ 2 ] = normalize( coords[ 2 ] );
	coords[ 3 ] = normalize( coords[ 3 ] );
	vec3 vectorFormFactor = vec3( 0.0 );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 0 ], coords[ 1 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 1 ], coords[ 2 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 2 ], coords[ 3 ] );
	vectorFormFactor += LTC_EdgeVectorFormFactor( coords[ 3 ], coords[ 0 ] );
	float result = LTC_ClippedSphereFormFactor( vectorFormFactor );
	return vec3( result );
}
#if defined( USE_SHEEN )
float D_Charlie( float roughness, float dotNH ) {
	float alpha = pow2( roughness );
	float invAlpha = 1.0 / alpha;
	float cos2h = dotNH * dotNH;
	float sin2h = max( 1.0 - cos2h, 0.0078125 );
	return ( 2.0 + invAlpha ) * pow( sin2h, invAlpha * 0.5 ) / ( 2.0 * PI );
}
float V_Neubelt( float dotNV, float dotNL ) {
	return saturate( 1.0 / ( 4.0 * ( dotNL + dotNV - dotNL * dotNV ) ) );
}
vec3 BRDF_Sheen( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, vec3 sheenColor, const in float sheenRoughness ) {
	vec3 halfDir = normalize( lightDir + viewDir );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	float dotNH = saturate( dot( normal, halfDir ) );
	float D = D_Charlie( sheenRoughness, dotNH );
	float V = V_Neubelt( dotNV, dotNL );
	return sheenColor * ( D * V );
}
#endif
float IBLSheenBRDF( const in vec3 normal, const in vec3 viewDir, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	float r2 = roughness * roughness;
	float rInv = 1.0 / ( roughness + 0.1 );
	float a = -1.9362 + 1.0678 * roughness + 0.4573 * r2 - 0.8469 * rInv;
	float b = -0.6014 + 0.5538 * roughness - 0.4670 * r2 - 0.1255 * rInv;
	float DG = exp( a * dotNV + b );
	return saturate( DG );
}
vec3 EnvironmentBRDF( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness ) {
	float dotNV = saturate( dot( normal, viewDir ) );
	vec2 fab = texture2D( dfgLUT, vec2( roughness, dotNV ) ).rg;
	return specularColor * fab.x + specularF90 * fab.y;
}
#ifdef USE_IRIDESCENCE
void computeMultiscatteringIridescence( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float iridescence, const in vec3 iridescenceF0, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#else
void computeMultiscattering( const in vec3 normal, const in vec3 viewDir, const in vec3 specularColor, const in float specularF90, const in float roughness, inout vec3 singleScatter, inout vec3 multiScatter ) {
#endif
	float dotNV = saturate( dot( normal, viewDir ) );
	vec2 fab = texture2D( dfgLUT, vec2( roughness, dotNV ) ).rg;
	#ifdef USE_IRIDESCENCE
		vec3 Fr = mix( specularColor, iridescenceF0, iridescence );
	#else
		vec3 Fr = specularColor;
	#endif
	vec3 FssEss = Fr * fab.x + specularF90 * fab.y;
	float Ess = fab.x + fab.y;
	float Ems = 1.0 - Ess;
	vec3 Favg = Fr + ( 1.0 - Fr ) * 0.047619;	vec3 Fms = FssEss * Favg / ( 1.0 - Ems * Favg );
	singleScatter += FssEss;
	multiScatter += Fms * Ems;
}
vec3 BRDF_GGX_Multiscatter( const in vec3 lightDir, const in vec3 viewDir, const in vec3 normal, const in PhysicalMaterial material ) {
	vec3 singleScatter = BRDF_GGX( lightDir, viewDir, normal, material );
	float dotNL = saturate( dot( normal, lightDir ) );
	float dotNV = saturate( dot( normal, viewDir ) );
	vec2 dfgV = texture2D( dfgLUT, vec2( material.roughness, dotNV ) ).rg;
	vec2 dfgL = texture2D( dfgLUT, vec2( material.roughness, dotNL ) ).rg;
	vec3 FssEss_V = material.specularColorBlended * dfgV.x + material.specularF90 * dfgV.y;
	vec3 FssEss_L = material.specularColorBlended * dfgL.x + material.specularF90 * dfgL.y;
	float Ess_V = dfgV.x + dfgV.y;
	float Ess_L = dfgL.x + dfgL.y;
	float Ems_V = 1.0 - Ess_V;
	float Ems_L = 1.0 - Ess_L;
	vec3 Favg = material.specularColorBlended + ( 1.0 - material.specularColorBlended ) * 0.047619;
	vec3 Fms = FssEss_V * FssEss_L * Favg / ( 1.0 - Ems_V * Ems_L * Favg + EPSILON );
	float compensationFactor = Ems_V * Ems_L;
	vec3 multiScatter = Fms * compensationFactor;
	return singleScatter + multiScatter;
}
#if NUM_RECT_AREA_LIGHTS > 0
	void RE_Direct_RectArea_Physical( const in RectAreaLight rectAreaLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
		vec3 normal = geometryNormal;
		vec3 viewDir = geometryViewDir;
		vec3 position = geometryPosition;
		vec3 lightPos = rectAreaLight.position;
		vec3 halfWidth = rectAreaLight.halfWidth;
		vec3 halfHeight = rectAreaLight.halfHeight;
		vec3 lightColor = rectAreaLight.color;
		float roughness = material.roughness;
		vec3 rectCoords[ 4 ];
		rectCoords[ 0 ] = lightPos + halfWidth - halfHeight;		rectCoords[ 1 ] = lightPos - halfWidth - halfHeight;
		rectCoords[ 2 ] = lightPos - halfWidth + halfHeight;
		rectCoords[ 3 ] = lightPos + halfWidth + halfHeight;
		vec2 uv = LTC_Uv( normal, viewDir, roughness );
		vec4 t1 = texture2D( ltc_1, uv );
		vec4 t2 = texture2D( ltc_2, uv );
		mat3 mInv = mat3(
			vec3( t1.x, 0, t1.y ),
			vec3(    0, 1,    0 ),
			vec3( t1.z, 0, t1.w )
		);
		vec3 fresnel = ( material.specularColorBlended * t2.x + ( material.specularF90 - material.specularColorBlended ) * t2.y );
		reflectedLight.directSpecular += lightColor * fresnel * LTC_Evaluate( normal, viewDir, position, mInv, rectCoords );
		reflectedLight.directDiffuse += lightColor * material.diffuseContribution * LTC_Evaluate( normal, viewDir, position, mat3( 1.0 ), rectCoords );
		#ifdef USE_CLEARCOAT
			vec3 Ncc = geometryClearcoatNormal;
			vec2 uvClearcoat = LTC_Uv( Ncc, viewDir, material.clearcoatRoughness );
			vec4 t1Clearcoat = texture2D( ltc_1, uvClearcoat );
			vec4 t2Clearcoat = texture2D( ltc_2, uvClearcoat );
			mat3 mInvClearcoat = mat3(
				vec3( t1Clearcoat.x, 0, t1Clearcoat.y ),
				vec3(             0, 1,             0 ),
				vec3( t1Clearcoat.z, 0, t1Clearcoat.w )
			);
			vec3 fresnelClearcoat = material.clearcoatF0 * t2Clearcoat.x + ( material.clearcoatF90 - material.clearcoatF0 ) * t2Clearcoat.y;
			clearcoatSpecularDirect += lightColor * fresnelClearcoat * LTC_Evaluate( Ncc, viewDir, position, mInvClearcoat, rectCoords );
		#endif
	}
#endif
void RE_Direct_Physical( const in IncidentLight directLight, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	float dotNL = saturate( dot( geometryNormal, directLight.direction ) );
	vec3 irradiance = dotNL * directLight.color;
	#ifdef USE_CLEARCOAT
		float dotNLcc = saturate( dot( geometryClearcoatNormal, directLight.direction ) );
		vec3 ccIrradiance = dotNLcc * directLight.color;
		clearcoatSpecularDirect += ccIrradiance * BRDF_GGX_Clearcoat( directLight.direction, geometryViewDir, geometryClearcoatNormal, material );
	#endif
	#ifdef USE_SHEEN
 
 		sheenSpecularDirect += irradiance * BRDF_Sheen( directLight.direction, geometryViewDir, geometryNormal, material.sheenColor, material.sheenRoughness );
 
 		float sheenAlbedoV = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
 		float sheenAlbedoL = IBLSheenBRDF( geometryNormal, directLight.direction, material.sheenRoughness );
 
 		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * max( sheenAlbedoV, sheenAlbedoL );
 
 		irradiance *= sheenEnergyComp;
 
 	#endif
	reflectedLight.directSpecular += irradiance * BRDF_GGX_Multiscatter( directLight.direction, geometryViewDir, geometryNormal, material );
	reflectedLight.directDiffuse += irradiance * BRDF_Lambert( material.diffuseContribution );
}
void RE_IndirectDiffuse_Physical( const in vec3 irradiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight ) {
	vec3 diffuse = irradiance * BRDF_Lambert( material.diffuseContribution );
	#ifdef USE_SHEEN
		float sheenAlbedo = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * sheenAlbedo;
		diffuse *= sheenEnergyComp;
	#endif
	reflectedLight.indirectDiffuse += diffuse;
}
void RE_IndirectSpecular_Physical( const in vec3 radiance, const in vec3 irradiance, const in vec3 clearcoatRadiance, const in vec3 geometryPosition, const in vec3 geometryNormal, const in vec3 geometryViewDir, const in vec3 geometryClearcoatNormal, const in PhysicalMaterial material, inout ReflectedLight reflectedLight) {
	#ifdef USE_CLEARCOAT
		clearcoatSpecularIndirect += clearcoatRadiance * EnvironmentBRDF( geometryClearcoatNormal, geometryViewDir, material.clearcoatF0, material.clearcoatF90, material.clearcoatRoughness );
	#endif
	#ifdef USE_SHEEN
		sheenSpecularIndirect += irradiance * material.sheenColor * IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness ) * RECIPROCAL_PI;
 	#endif
	vec3 singleScatteringDielectric = vec3( 0.0 );
	vec3 multiScatteringDielectric = vec3( 0.0 );
	vec3 singleScatteringMetallic = vec3( 0.0 );
	vec3 multiScatteringMetallic = vec3( 0.0 );
	#ifdef USE_IRIDESCENCE
		computeMultiscatteringIridescence( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.iridescence, material.iridescenceFresnelDielectric, material.roughness, singleScatteringDielectric, multiScatteringDielectric );
		computeMultiscatteringIridescence( geometryNormal, geometryViewDir, material.diffuseColor, material.specularF90, material.iridescence, material.iridescenceFresnelMetallic, material.roughness, singleScatteringMetallic, multiScatteringMetallic );
	#else
		computeMultiscattering( geometryNormal, geometryViewDir, material.specularColor, material.specularF90, material.roughness, singleScatteringDielectric, multiScatteringDielectric );
		computeMultiscattering( geometryNormal, geometryViewDir, material.diffuseColor, material.specularF90, material.roughness, singleScatteringMetallic, multiScatteringMetallic );
	#endif
	vec3 singleScattering = mix( singleScatteringDielectric, singleScatteringMetallic, material.metalness );
	vec3 multiScattering = mix( multiScatteringDielectric, multiScatteringMetallic, material.metalness );
	vec3 totalScatteringDielectric = singleScatteringDielectric + multiScatteringDielectric;
	vec3 diffuse = material.diffuseContribution * ( 1.0 - totalScatteringDielectric );
	vec3 cosineWeightedIrradiance = irradiance * RECIPROCAL_PI;
	vec3 indirectSpecular = radiance * singleScattering;
	indirectSpecular += multiScattering * cosineWeightedIrradiance;
	vec3 indirectDiffuse = diffuse * cosineWeightedIrradiance;
	#ifdef USE_SHEEN
		float sheenAlbedo = IBLSheenBRDF( geometryNormal, geometryViewDir, material.sheenRoughness );
		float sheenEnergyComp = 1.0 - max3( material.sheenColor ) * sheenAlbedo;
		indirectSpecular *= sheenEnergyComp;
		indirectDiffuse *= sheenEnergyComp;
	#endif
	reflectedLight.indirectSpecular += indirectSpecular;
	reflectedLight.indirectDiffuse += indirectDiffuse;
}
#define RE_Direct				RE_Direct_Physical
#define RE_Direct_RectArea		RE_Direct_RectArea_Physical
#define RE_IndirectDiffuse		RE_IndirectDiffuse_Physical
#define RE_IndirectSpecular		RE_IndirectSpecular_Physical
float computeSpecularOcclusion( const in float dotNV, const in float ambientOcclusion, const in float roughness ) {
	return saturate( pow( dotNV + ambientOcclusion, exp2( - 16.0 * roughness - 1.0 ) ) - 1.0 + ambientOcclusion );
}`,lights_fragment_begin:`
vec3 geometryPosition = - vViewPosition;
vec3 geometryNormal = normal;
vec3 geometryViewDir = ( isOrthographic ) ? vec3( 0, 0, 1 ) : normalize( vViewPosition );
vec3 geometryClearcoatNormal = vec3( 0.0 );
#ifdef USE_CLEARCOAT
	geometryClearcoatNormal = clearcoatNormal;
#endif
#ifdef USE_IRIDESCENCE
	float dotNVi = saturate( dot( normal, geometryViewDir ) );
	if ( material.iridescenceThickness == 0.0 ) {
		material.iridescence = 0.0;
	} else {
		material.iridescence = saturate( material.iridescence );
	}
	if ( material.iridescence > 0.0 ) {
		material.iridescenceFresnelDielectric = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.specularColor );
		material.iridescenceFresnelMetallic = evalIridescence( 1.0, material.iridescenceIOR, dotNVi, material.iridescenceThickness, material.diffuseColor );
		material.iridescenceFresnel = mix( material.iridescenceFresnelDielectric, material.iridescenceFresnelMetallic, material.metalness );
		material.iridescenceF0 = Schlick_to_F0( material.iridescenceFresnel, 1.0, dotNVi );
	}
#endif
IncidentLight directLight;
#if ( NUM_POINT_LIGHTS > 0 ) && defined( RE_Direct )
	PointLight pointLight;
	#if defined( USE_SHADOWMAP ) && NUM_POINT_LIGHT_SHADOWS > 0
	PointLightShadow pointLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHTS; i ++ ) {
		pointLight = pointLights[ i ];
		getPointLightInfo( pointLight, geometryPosition, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_POINT_LIGHT_SHADOWS ) && ( defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_BASIC ) )
		pointLightShadow = pointLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getPointShadow( pointShadowMap[ i ], pointLightShadow.shadowMapSize, pointLightShadow.shadowIntensity, pointLightShadow.shadowBias, pointLightShadow.shadowRadius, vPointShadowCoord[ i ], pointLightShadow.shadowCameraNear, pointLightShadow.shadowCameraFar ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_SPOT_LIGHTS > 0 ) && defined( RE_Direct )
	SpotLight spotLight;
	vec4 spotColor;
	vec3 spotLightCoord;
	bool inSpotLightMap;
	#if defined( USE_SHADOWMAP ) && NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHTS; i ++ ) {
		spotLight = spotLights[ i ];
		getSpotLightInfo( spotLight, geometryPosition, directLight );
		#if ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#define SPOT_LIGHT_MAP_INDEX UNROLLED_LOOP_INDEX
		#elif ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		#define SPOT_LIGHT_MAP_INDEX NUM_SPOT_LIGHT_MAPS
		#else
		#define SPOT_LIGHT_MAP_INDEX ( UNROLLED_LOOP_INDEX - NUM_SPOT_LIGHT_SHADOWS + NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS )
		#endif
		#if ( SPOT_LIGHT_MAP_INDEX < NUM_SPOT_LIGHT_MAPS )
			spotLightCoord = vSpotLightCoord[ i ].xyz / vSpotLightCoord[ i ].w;
			inSpotLightMap = all( lessThan( abs( spotLightCoord * 2. - 1. ), vec3( 1.0 ) ) );
			spotColor = texture2D( spotLightMap[ SPOT_LIGHT_MAP_INDEX ], spotLightCoord.xy );
			directLight.color = inSpotLightMap ? directLight.color * spotColor.rgb : directLight.color;
		#endif
		#undef SPOT_LIGHT_MAP_INDEX
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
		spotLightShadow = spotLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( spotShadowMap[ i ], spotLightShadow.shadowMapSize, spotLightShadow.shadowIntensity, spotLightShadow.shadowBias, spotLightShadow.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
	DirectionalLight directionalLight;
	#if defined( USE_SHADOWMAP ) && NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLightShadow;
	#endif
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHTS; i ++ ) {
		directionalLight = directionalLights[ i ];
		getDirectionalLightInfo( directionalLight, directLight );
		#if defined( USE_SHADOWMAP ) && ( UNROLLED_LOOP_INDEX < NUM_DIR_LIGHT_SHADOWS )
		directionalLightShadow = directionalLightShadows[ i ];
		directLight.color *= ( directLight.visible && receiveShadow ) ? getShadow( directionalShadowMap[ i ], directionalLightShadow.shadowMapSize, directionalLightShadow.shadowIntensity, directionalLightShadow.shadowBias, directionalLightShadow.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
		#endif
		RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if ( NUM_RECT_AREA_LIGHTS > 0 ) && defined( RE_Direct_RectArea )
	RectAreaLight rectAreaLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_RECT_AREA_LIGHTS; i ++ ) {
		rectAreaLight = rectAreaLights[ i ];
		RE_Direct_RectArea( rectAreaLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
	}
	#pragma unroll_loop_end
#endif
#if defined( RE_IndirectDiffuse )
	vec3 iblIrradiance = vec3( 0.0 );
	vec3 irradiance = getAmbientLightIrradiance( ambientLightColor );
	#if defined( USE_LIGHT_PROBES )
		irradiance += getLightProbeIrradiance( lightProbe, geometryNormal );
	#endif
	#if ( NUM_HEMI_LIGHTS > 0 )
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_HEMI_LIGHTS; i ++ ) {
			irradiance += getHemisphereLightIrradiance( hemisphereLights[ i ], geometryNormal );
		}
		#pragma unroll_loop_end
	#endif
	#ifdef USE_LIGHT_PROBES_GRID
		vec3 probeWorldPos = ( ( vec4( geometryPosition, 1.0 ) - viewMatrix[ 3 ] ) * viewMatrix ).xyz;
		vec3 probeWorldNormal = transformNormalByInverseViewMatrix( geometryNormal, viewMatrix );
		irradiance += getLightProbeGridIrradiance( probeWorldPos, probeWorldNormal );
	#endif
#endif
#if defined( RE_IndirectSpecular )
	vec3 radiance = vec3( 0.0 );
	vec3 clearcoatRadiance = vec3( 0.0 );
#endif`,lights_fragment_maps:`#if defined( RE_IndirectDiffuse )
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		vec3 lightMapIrradiance = lightMapTexel.rgb * lightMapIntensity;
		irradiance += lightMapIrradiance;
	#endif
	#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
		#if defined( STANDARD ) || defined( LAMBERT ) || defined( PHONG )
			iblIrradiance += getIBLIrradiance( geometryNormal );
		#endif
	#endif
#endif
#if defined( USE_ENVMAP ) && defined( RE_IndirectSpecular )
	#ifdef USE_ANISOTROPY
		radiance += getIBLAnisotropyRadiance( geometryViewDir, geometryNormal, material.roughness, material.anisotropyB, material.anisotropy );
	#else
		radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );
	#endif
	#ifdef USE_CLEARCOAT
		clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );
	#endif
#endif`,lights_fragment_end:`#if defined( RE_IndirectDiffuse )
	#if defined( LAMBERT ) || defined( PHONG )
		irradiance += iblIrradiance;
	#endif
	RE_IndirectDiffuse( irradiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif
#if defined( RE_IndirectSpecular )
	RE_IndirectSpecular( radiance, iblIrradiance, clearcoatRadiance, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
#endif`,lightprobes_pars_fragment:`#ifdef USE_LIGHT_PROBES_GRID
uniform highp sampler3D probesSH;
uniform vec3 probesMin;
uniform vec3 probesMax;
uniform vec3 probesResolution;
vec3 getLightProbeGridIrradiance( vec3 worldPos, vec3 worldNormal ) {
	vec3 res = probesResolution;
	vec3 gridRange = probesMax - probesMin;
	vec3 resMinusOne = res - 1.0;
	vec3 probeSpacing = gridRange / resMinusOne;
	vec3 samplePos = worldPos + worldNormal * probeSpacing * 0.5;
	vec3 uvw = clamp( ( samplePos - probesMin ) / gridRange, 0.0, 1.0 );
	uvw = uvw * resMinusOne / res + 0.5 / res;
	float nz          = res.z;
	float paddedSlices = nz + 2.0;
	float atlasDepth  = 7.0 * paddedSlices;
	float uvZBase     = uvw.z * nz + 1.0;
	vec4 s0 = texture( probesSH, vec3( uvw.xy, ( uvZBase                       ) / atlasDepth ) );
	vec4 s1 = texture( probesSH, vec3( uvw.xy, ( uvZBase +       paddedSlices   ) / atlasDepth ) );
	vec4 s2 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 2.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s3 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 3.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s4 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 4.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s5 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 5.0 * paddedSlices   ) / atlasDepth ) );
	vec4 s6 = texture( probesSH, vec3( uvw.xy, ( uvZBase + 6.0 * paddedSlices   ) / atlasDepth ) );
	vec3 c0 = s0.xyz;
	vec3 c1 = vec3( s0.w, s1.xy );
	vec3 c2 = vec3( s1.zw, s2.x );
	vec3 c3 = s2.yzw;
	vec3 c4 = s3.xyz;
	vec3 c5 = vec3( s3.w, s4.xy );
	vec3 c6 = vec3( s4.zw, s5.x );
	vec3 c7 = s5.yzw;
	vec3 c8 = s6.xyz;
	float x = worldNormal.x, y = worldNormal.y, z = worldNormal.z;
	vec3 result = c0 * 0.886227;
	result += c1 * 2.0 * 0.511664 * y;
	result += c2 * 2.0 * 0.511664 * z;
	result += c3 * 2.0 * 0.511664 * x;
	result += c4 * 2.0 * 0.429043 * x * y;
	result += c5 * 2.0 * 0.429043 * y * z;
	result += c6 * ( 0.743125 * z * z - 0.247708 );
	result += c7 * 2.0 * 0.429043 * x * z;
	result += c8 * 0.429043 * ( x * x - y * y );
	return max( result, vec3( 0.0 ) );
}
#endif`,logdepthbuf_fragment:`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	gl_FragDepth = vIsPerspective == 0.0 ? gl_FragCoord.z : log2( vFragDepth ) * logDepthBufFC * 0.5;
#endif`,logdepthbuf_pars_fragment:`#if defined( USE_LOGARITHMIC_DEPTH_BUFFER )
	uniform float logDepthBufFC;
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,logdepthbuf_pars_vertex:`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	varying float vFragDepth;
	varying float vIsPerspective;
#endif`,logdepthbuf_vertex:`#ifdef USE_LOGARITHMIC_DEPTH_BUFFER
	vFragDepth = 1.0 + gl_Position.w;
	vIsPerspective = float( isPerspectiveMatrix( projectionMatrix ) );
#endif`,map_fragment:`#ifdef USE_MAP
	vec4 sampledDiffuseColor = texture2D( map, vMapUv );
	#ifdef DECODE_VIDEO_TEXTURE
		sampledDiffuseColor = sRGBTransferEOTF( sampledDiffuseColor );
	#endif
	diffuseColor *= sampledDiffuseColor;
#endif`,map_pars_fragment:`#ifdef USE_MAP
	uniform sampler2D map;
#endif`,map_particle_fragment:`#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
	#if defined( USE_POINTS_UV )
		vec2 uv = vUv;
	#else
		vec2 uv = ( uvTransform * vec3( gl_PointCoord.x, 1.0 - gl_PointCoord.y, 1 ) ).xy;
	#endif
#endif
#ifdef USE_MAP
	diffuseColor *= texture2D( map, uv );
#endif
#ifdef USE_ALPHAMAP
	diffuseColor.a *= texture2D( alphaMap, uv ).g;
#endif`,map_particle_pars_fragment:`#if defined( USE_POINTS_UV )
	varying vec2 vUv;
#else
	#if defined( USE_MAP ) || defined( USE_ALPHAMAP )
		uniform mat3 uvTransform;
	#endif
#endif
#ifdef USE_MAP
	uniform sampler2D map;
#endif
#ifdef USE_ALPHAMAP
	uniform sampler2D alphaMap;
#endif`,metalnessmap_fragment:`float metalnessFactor = metalness;
#ifdef USE_METALNESSMAP
	vec4 texelMetalness = texture2D( metalnessMap, vMetalnessMapUv );
	metalnessFactor *= texelMetalness.b;
#endif`,metalnessmap_pars_fragment:`#ifdef USE_METALNESSMAP
	uniform sampler2D metalnessMap;
#endif`,morphinstance_vertex:`#ifdef USE_INSTANCING_MORPH
	float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	float morphTargetBaseInfluence = texelFetch( morphTexture, ivec2( 0, gl_InstanceID ), 0 ).r;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		morphTargetInfluences[i] =  texelFetch( morphTexture, ivec2( i + 1, gl_InstanceID ), 0 ).r;
	}
#endif`,morphcolor_vertex:`#if defined( USE_MORPHCOLORS )
	vColor *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		#if defined( USE_COLOR_ALPHA )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ) * morphTargetInfluences[ i ];
		#elif defined( USE_COLOR )
			if ( morphTargetInfluences[ i ] != 0.0 ) vColor += getMorph( gl_VertexID, i, 2 ).rgb * morphTargetInfluences[ i ];
		#endif
	}
#endif`,morphnormal_vertex:`#ifdef USE_MORPHNORMALS
	objectNormal *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) objectNormal += getMorph( gl_VertexID, i, 1 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,morphtarget_pars_vertex:`#ifdef USE_MORPHTARGETS
	#ifndef USE_INSTANCING_MORPH
		uniform float morphTargetBaseInfluence;
		uniform float morphTargetInfluences[ MORPHTARGETS_COUNT ];
	#endif
	uniform sampler2DArray morphTargetsTexture;
	uniform ivec2 morphTargetsTextureSize;
	vec4 getMorph( const in int vertexIndex, const in int morphTargetIndex, const in int offset ) {
		int texelIndex = vertexIndex * MORPHTARGETS_TEXTURE_STRIDE + offset;
		int y = texelIndex / morphTargetsTextureSize.x;
		int x = texelIndex - y * morphTargetsTextureSize.x;
		ivec3 morphUV = ivec3( x, y, morphTargetIndex );
		return texelFetch( morphTargetsTexture, morphUV, 0 );
	}
#endif`,morphtarget_vertex:`#ifdef USE_MORPHTARGETS
	transformed *= morphTargetBaseInfluence;
	for ( int i = 0; i < MORPHTARGETS_COUNT; i ++ ) {
		if ( morphTargetInfluences[ i ] != 0.0 ) transformed += getMorph( gl_VertexID, i, 0 ).xyz * morphTargetInfluences[ i ];
	}
#endif`,normal_fragment_begin:`float faceDirection = gl_FrontFacing ? 1.0 : - 1.0;
#ifdef FLAT_SHADED
	vec3 fdx = dFdx( vViewPosition );
	vec3 fdy = dFdy( vViewPosition );
	vec3 normal = normalize( cross( fdx, fdy ) );
#else
	vec3 normal = normalize( vNormal );
	#ifdef DOUBLE_SIDED
		normal *= faceDirection;
	#endif
#endif
#if defined( USE_NORMALMAP_TANGENTSPACE ) || defined( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY )
	#ifdef USE_TANGENT
		mat3 tbn = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn = getTangentFrame( - vViewPosition, normal,
		#if defined( USE_NORMALMAP )
			vNormalMapUv
		#elif defined( USE_CLEARCOAT_NORMALMAP )
			vClearcoatNormalMapUv
		#else
			vUv
		#endif
		);
	#endif
	#ifdef DOUBLE_SIDED
		tbn[0] *= faceDirection;
		tbn[1] *= faceDirection;
	#endif
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	#ifdef USE_TANGENT
		mat3 tbn2 = mat3( normalize( vTangent ), normalize( vBitangent ), normal );
	#else
		mat3 tbn2 = getTangentFrame( - vViewPosition, normal, vClearcoatNormalMapUv );
	#endif
	#ifdef DOUBLE_SIDED
		tbn2[0] *= faceDirection;
		tbn2[1] *= faceDirection;
	#endif
#endif
vec3 nonPerturbedNormal = normal;`,normal_fragment_maps:`#ifdef USE_NORMALMAP_OBJECTSPACE
	normal = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#ifdef FLIP_SIDED
		normal = - normal;
	#endif
	#ifdef DOUBLE_SIDED
		normal = normal * faceDirection;
	#endif
	normal = normalize( normalMatrix * normal );
#elif defined( USE_NORMALMAP_TANGENTSPACE )
	vec3 mapN = texture2D( normalMap, vNormalMapUv ).xyz * 2.0 - 1.0;
	#if defined( USE_PACKED_NORMALMAP )
		mapN = vec3( mapN.xy, sqrt( saturate( 1.0 - dot( mapN.xy, mapN.xy ) ) ) );
	#endif
	mapN.xy *= normalScale;
	normal = normalize( tbn * mapN );
#elif defined( USE_BUMPMAP )
	normal = perturbNormalArb( - vViewPosition, normal, dHdxy_fwd(), faceDirection );
#endif`,normal_pars_fragment:`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,normal_pars_vertex:`#ifndef FLAT_SHADED
	varying vec3 vNormal;
	#ifdef USE_TANGENT
		varying vec3 vTangent;
		varying vec3 vBitangent;
	#endif
#endif`,normal_vertex:`#ifndef FLAT_SHADED
	vNormal = normalize( transformedNormal );
	#ifdef USE_TANGENT
		vTangent = normalize( transformedTangent );
		vBitangent = normalize( cross( vNormal, vTangent ) * tangent.w );
		#ifdef FLIP_SIDED
			vBitangent = - vBitangent;
		#endif
	#endif
#endif`,normalmap_pars_fragment:`#ifdef USE_NORMALMAP
	uniform sampler2D normalMap;
	uniform vec2 normalScale;
#endif
#ifdef USE_NORMALMAP_OBJECTSPACE
	uniform mat3 normalMatrix;
#endif
#if ! defined ( USE_TANGENT ) && ( defined ( USE_NORMALMAP_TANGENTSPACE ) || defined ( USE_CLEARCOAT_NORMALMAP ) || defined( USE_ANISOTROPY ) )
	mat3 getTangentFrame( vec3 eye_pos, vec3 surf_norm, vec2 uv ) {
		vec3 q0 = dFdx( eye_pos.xyz );
		vec3 q1 = dFdy( eye_pos.xyz );
		vec2 st0 = dFdx( uv.st );
		vec2 st1 = dFdy( uv.st );
		vec3 N = surf_norm;
		vec3 q1perp = cross( q1, N );
		vec3 q0perp = cross( N, q0 );
		vec3 T = q1perp * st0.x + q0perp * st1.x;
		vec3 B = q1perp * st0.y + q0perp * st1.y;
		float det = max( dot( T, T ), dot( B, B ) );
		float scale = ( det == 0.0 ) ? 0.0 : inversesqrt( det );
		return mat3( T * scale, B * scale, N );
	}
#endif`,clearcoat_normal_fragment_begin:`#ifdef USE_CLEARCOAT
	vec3 clearcoatNormal = nonPerturbedNormal;
#endif`,clearcoat_normal_fragment_maps:`#ifdef USE_CLEARCOAT_NORMALMAP
	vec3 clearcoatMapN = texture2D( clearcoatNormalMap, vClearcoatNormalMapUv ).xyz * 2.0 - 1.0;
	clearcoatMapN.xy *= clearcoatNormalScale;
	clearcoatNormal = normalize( tbn2 * clearcoatMapN );
#endif`,clearcoat_pars_fragment:`#ifdef USE_CLEARCOATMAP
	uniform sampler2D clearcoatMap;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform sampler2D clearcoatNormalMap;
	uniform vec2 clearcoatNormalScale;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform sampler2D clearcoatRoughnessMap;
#endif`,iridescence_pars_fragment:`#ifdef USE_IRIDESCENCEMAP
	uniform sampler2D iridescenceMap;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform sampler2D iridescenceThicknessMap;
#endif`,opaque_fragment:`#ifdef OPAQUE
diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
diffuseColor.a *= material.transmissionAlpha;
#endif
gl_FragColor = vec4( outgoingLight, diffuseColor.a );`,packing:`vec3 packNormalToRGB( const in vec3 normal ) {
	return normalize( normal ) * 0.5 + 0.5;
}
vec3 unpackRGBToNormal( const in vec3 rgb ) {
	return 2.0 * rgb.xyz - 1.0;
}
const float PackUpscale = 256. / 255.;const float UnpackDownscale = 255. / 256.;const float ShiftRight8 = 1. / 256.;
const float Inv255 = 1. / 255.;
const vec4 PackFactors = vec4( 1.0, 256.0, 256.0 * 256.0, 256.0 * 256.0 * 256.0 );
const vec2 UnpackFactors2 = vec2( UnpackDownscale, 1.0 / PackFactors.g );
const vec3 UnpackFactors3 = vec3( UnpackDownscale / PackFactors.rg, 1.0 / PackFactors.b );
const vec4 UnpackFactors4 = vec4( UnpackDownscale / PackFactors.rgb, 1.0 / PackFactors.a );
vec4 packDepthToRGBA( const in float v ) {
	if( v <= 0.0 )
		return vec4( 0., 0., 0., 0. );
	if( v >= 1.0 )
		return vec4( 1., 1., 1., 1. );
	float vuf;
	float af = modf( v * PackFactors.a, vuf );
	float bf = modf( vuf * ShiftRight8, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec4( vuf * Inv255, gf * PackUpscale, bf * PackUpscale, af );
}
vec3 packDepthToRGB( const in float v ) {
	if( v <= 0.0 )
		return vec3( 0., 0., 0. );
	if( v >= 1.0 )
		return vec3( 1., 1., 1. );
	float vuf;
	float bf = modf( v * PackFactors.b, vuf );
	float gf = modf( vuf * ShiftRight8, vuf );
	return vec3( vuf * Inv255, gf * PackUpscale, bf );
}
vec2 packDepthToRG( const in float v ) {
	if( v <= 0.0 )
		return vec2( 0., 0. );
	if( v >= 1.0 )
		return vec2( 1., 1. );
	float vuf;
	float gf = modf( v * 256., vuf );
	return vec2( vuf * Inv255, gf );
}
float unpackRGBAToDepth( const in vec4 v ) {
	return dot( v, UnpackFactors4 );
}
float unpackRGBToDepth( const in vec3 v ) {
	return dot( v, UnpackFactors3 );
}
float unpackRGToDepth( const in vec2 v ) {
	return v.r * UnpackFactors2.r + v.g * UnpackFactors2.g;
}
vec4 pack2HalfToRGBA( const in vec2 v ) {
	vec4 r = vec4( v.x, fract( v.x * 255.0 ), v.y, fract( v.y * 255.0 ) );
	return vec4( r.x - r.y / 255.0, r.y, r.z - r.w / 255.0, r.w );
}
vec2 unpackRGBATo2Half( const in vec4 v ) {
	return vec2( v.x + ( v.y / 255.0 ), v.z + ( v.w / 255.0 ) );
}
float viewZToOrthographicDepth( const in float viewZ, const in float near, const in float far ) {
	return ( viewZ + near ) / ( near - far );
}
float orthographicDepthToViewZ( const in float depth, const in float near, const in float far ) {
	#ifdef USE_REVERSED_DEPTH_BUFFER
	
		return depth * ( far - near ) - far;
	#else
		return depth * ( near - far ) - near;
	#endif
}
float viewZToPerspectiveDepth( const in float viewZ, const in float near, const in float far ) {
	return ( ( near + viewZ ) * far ) / ( ( far - near ) * viewZ );
}
float perspectiveDepthToViewZ( const in float depth, const in float near, const in float far ) {
	
	#ifdef USE_REVERSED_DEPTH_BUFFER
		return ( near * far ) / ( ( near - far ) * depth - near );
	#else
		return ( near * far ) / ( ( far - near ) * depth - far );
	#endif
}`,premultiplied_alpha_fragment:`#ifdef PREMULTIPLIED_ALPHA
	gl_FragColor.rgb *= gl_FragColor.a;
#endif`,project_vertex:`vec4 mvPosition = vec4( transformed, 1.0 );
#ifdef USE_BATCHING
	mvPosition = batchingMatrix * mvPosition;
#endif
#ifdef USE_INSTANCING
	mvPosition = instanceMatrix * mvPosition;
#endif
mvPosition = modelViewMatrix * mvPosition;
gl_Position = projectionMatrix * mvPosition;`,dithering_fragment:`#ifdef DITHERING
	gl_FragColor.rgb = dithering( gl_FragColor.rgb );
#endif`,dithering_pars_fragment:`#ifdef DITHERING
	vec3 dithering( vec3 color ) {
		float grid_position = rand( gl_FragCoord.xy );
		vec3 dither_shift_RGB = vec3( 0.25 / 255.0, -0.25 / 255.0, 0.25 / 255.0 );
		dither_shift_RGB = mix( 2.0 * dither_shift_RGB, -2.0 * dither_shift_RGB, grid_position );
		return color + dither_shift_RGB;
	}
#endif`,roughnessmap_fragment:`float roughnessFactor = roughness;
#ifdef USE_ROUGHNESSMAP
	vec4 texelRoughness = texture2D( roughnessMap, vRoughnessMapUv );
	roughnessFactor *= texelRoughness.g;
#endif`,roughnessmap_pars_fragment:`#ifdef USE_ROUGHNESSMAP
	uniform sampler2D roughnessMap;
#endif`,shadowmap_pars_fragment:`#if NUM_SPOT_LIGHT_COORDS > 0
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#if NUM_SPOT_LIGHT_MAPS > 0
	uniform sampler2D spotLightMap[ NUM_SPOT_LIGHT_MAPS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform sampler2DShadow directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		#else
			uniform sampler2D directionalShadowMap[ NUM_DIR_LIGHT_SHADOWS ];
		#endif
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform sampler2DShadow spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		#else
			uniform sampler2D spotShadowMap[ NUM_SPOT_LIGHT_SHADOWS ];
		#endif
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#if defined( SHADOWMAP_TYPE_PCF )
			uniform samplerCubeShadow pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		#elif defined( SHADOWMAP_TYPE_BASIC )
			uniform samplerCube pointShadowMap[ NUM_POINT_LIGHT_SHADOWS ];
		#endif
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
	#if defined( SHADOWMAP_TYPE_PCF )
		float interleavedGradientNoise( vec2 position ) {
			return fract( 52.9829189 * fract( dot( position, vec2( 0.06711056, 0.00583715 ) ) ) );
		}
		vec2 vogelDiskSample( int sampleIndex, int samplesCount, float phi ) {
			const float goldenAngle = 2.399963229728653;
			float r = sqrt( ( float( sampleIndex ) + 0.5 ) / float( samplesCount ) );
			float theta = float( sampleIndex ) * goldenAngle + phi;
			return vec2( cos( theta ), sin( theta ) ) * r;
		}
	#endif
	#if defined( SHADOWMAP_TYPE_PCF )
		float getShadow( sampler2DShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			shadowCoord.z += shadowBias;
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				vec2 texelSize = vec2( 1.0 ) / shadowMapSize;
				float radius = shadowRadius * texelSize.x;
				float phi = interleavedGradientNoise( gl_FragCoord.xy ) * PI2;
				shadow = (
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 0, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 1, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 2, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 3, 5, phi ) * radius, shadowCoord.z ) ) +
					texture( shadowMap, vec3( shadowCoord.xy + vogelDiskSample( 4, 5, phi ) * radius, shadowCoord.z ) )
				) * 0.2;
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#elif defined( SHADOWMAP_TYPE_VSM )
		float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				shadowCoord.z -= shadowBias;
			#else
				shadowCoord.z += shadowBias;
			#endif
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				vec2 distribution = texture2D( shadowMap, shadowCoord.xy ).rg;
				float mean = distribution.x;
				float variance = distribution.y * distribution.y;
				#ifdef USE_REVERSED_DEPTH_BUFFER
					float hard_shadow = step( mean, shadowCoord.z );
				#else
					float hard_shadow = step( shadowCoord.z, mean );
				#endif
				
				if ( hard_shadow == 1.0 ) {
					shadow = 1.0;
				} else {
					variance = max( variance, 0.0000001 );
					float d = shadowCoord.z - mean;
					float p_max = variance / ( variance + d * d );
					p_max = clamp( ( p_max - 0.3 ) / 0.65, 0.0, 1.0 );
					shadow = max( hard_shadow, p_max );
				}
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#else
		float getShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
			float shadow = 1.0;
			shadowCoord.xyz /= shadowCoord.w;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				shadowCoord.z -= shadowBias;
			#else
				shadowCoord.z += shadowBias;
			#endif
			bool inFrustum = shadowCoord.x >= 0.0 && shadowCoord.x <= 1.0 && shadowCoord.y >= 0.0 && shadowCoord.y <= 1.0;
			bool frustumTest = inFrustum && shadowCoord.z <= 1.0;
			if ( frustumTest ) {
				float depth = texture2D( shadowMap, shadowCoord.xy ).r;
				#ifdef USE_REVERSED_DEPTH_BUFFER
					shadow = step( depth, shadowCoord.z );
				#else
					shadow = step( shadowCoord.z, depth );
				#endif
			}
			return mix( 1.0, shadow, shadowIntensity );
		}
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
	#if defined( SHADOWMAP_TYPE_PCF )
	float getPointShadow( samplerCubeShadow shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		float shadow = 1.0;
		vec3 lightToPosition = shadowCoord.xyz;
		vec3 bd3D = normalize( lightToPosition );
		vec3 absVec = abs( lightToPosition );
		float viewSpaceZ = max( max( absVec.x, absVec.y ), absVec.z );
		if ( viewSpaceZ - shadowCameraFar <= 0.0 && viewSpaceZ - shadowCameraNear >= 0.0 ) {
			#ifdef USE_REVERSED_DEPTH_BUFFER
				float dp = ( shadowCameraNear * ( shadowCameraFar - viewSpaceZ ) ) / ( viewSpaceZ * ( shadowCameraFar - shadowCameraNear ) );
				dp -= shadowBias;
			#else
				float dp = ( shadowCameraFar * ( viewSpaceZ - shadowCameraNear ) ) / ( viewSpaceZ * ( shadowCameraFar - shadowCameraNear ) );
				dp += shadowBias;
			#endif
			float texelSize = shadowRadius / shadowMapSize.x;
			vec3 absDir = abs( bd3D );
			vec3 tangent = absDir.x > absDir.z ? vec3( 0.0, 1.0, 0.0 ) : vec3( 1.0, 0.0, 0.0 );
			tangent = normalize( cross( bd3D, tangent ) );
			vec3 bitangent = cross( bd3D, tangent );
			float phi = interleavedGradientNoise( gl_FragCoord.xy ) * PI2;
			vec2 sample0 = vogelDiskSample( 0, 5, phi );
			vec2 sample1 = vogelDiskSample( 1, 5, phi );
			vec2 sample2 = vogelDiskSample( 2, 5, phi );
			vec2 sample3 = vogelDiskSample( 3, 5, phi );
			vec2 sample4 = vogelDiskSample( 4, 5, phi );
			shadow = (
				texture( shadowMap, vec4( bd3D + ( tangent * sample0.x + bitangent * sample0.y ) * texelSize, dp ) ) +
				texture( shadowMap, vec4( bd3D + ( tangent * sample1.x + bitangent * sample1.y ) * texelSize, dp ) ) +
				texture( shadowMap, vec4( bd3D + ( tangent * sample2.x + bitangent * sample2.y ) * texelSize, dp ) ) +
				texture( shadowMap, vec4( bd3D + ( tangent * sample3.x + bitangent * sample3.y ) * texelSize, dp ) ) +
				texture( shadowMap, vec4( bd3D + ( tangent * sample4.x + bitangent * sample4.y ) * texelSize, dp ) )
			) * 0.2;
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
	#elif defined( SHADOWMAP_TYPE_BASIC )
	float getPointShadow( samplerCube shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
		float shadow = 1.0;
		vec3 lightToPosition = shadowCoord.xyz;
		vec3 absVec = abs( lightToPosition );
		float viewSpaceZ = max( max( absVec.x, absVec.y ), absVec.z );
		if ( viewSpaceZ - shadowCameraFar <= 0.0 && viewSpaceZ - shadowCameraNear >= 0.0 ) {
			float dp = ( shadowCameraFar * ( viewSpaceZ - shadowCameraNear ) ) / ( viewSpaceZ * ( shadowCameraFar - shadowCameraNear ) );
			dp += shadowBias;
			vec3 bd3D = normalize( lightToPosition );
			float depth = textureCube( shadowMap, bd3D ).r;
			#ifdef USE_REVERSED_DEPTH_BUFFER
				depth = 1.0 - depth;
			#endif
			shadow = step( dp, depth );
		}
		return mix( 1.0, shadow, shadowIntensity );
	}
	#endif
	#endif
#endif`,shadowmap_pars_vertex:`#if NUM_SPOT_LIGHT_COORDS > 0
	uniform mat4 spotLightMatrix[ NUM_SPOT_LIGHT_COORDS ];
	varying vec4 vSpotLightCoord[ NUM_SPOT_LIGHT_COORDS ];
#endif
#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
		uniform mat4 directionalShadowMatrix[ NUM_DIR_LIGHT_SHADOWS ];
		varying vec4 vDirectionalShadowCoord[ NUM_DIR_LIGHT_SHADOWS ];
		struct DirectionalLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform DirectionalLightShadow directionalLightShadows[ NUM_DIR_LIGHT_SHADOWS ];
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
		struct SpotLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
		};
		uniform SpotLightShadow spotLightShadows[ NUM_SPOT_LIGHT_SHADOWS ];
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		uniform mat4 pointShadowMatrix[ NUM_POINT_LIGHT_SHADOWS ];
		varying vec4 vPointShadowCoord[ NUM_POINT_LIGHT_SHADOWS ];
		struct PointLightShadow {
			float shadowIntensity;
			float shadowBias;
			float shadowNormalBias;
			float shadowRadius;
			vec2 shadowMapSize;
			float shadowCameraNear;
			float shadowCameraFar;
		};
		uniform PointLightShadow pointLightShadows[ NUM_POINT_LIGHT_SHADOWS ];
	#endif
#endif`,shadowmap_vertex:`#if ( defined( USE_SHADOWMAP ) && ( NUM_DIR_LIGHT_SHADOWS > 0 || NUM_POINT_LIGHT_SHADOWS > 0 ) ) || ( NUM_SPOT_LIGHT_COORDS > 0 )
	#ifdef HAS_NORMAL
		vec3 shadowWorldNormal = transformNormalByInverseViewMatrix( transformedNormal, viewMatrix );
	#else
		vec3 shadowWorldNormal = vec3( 0.0 );
	#endif
	vec4 shadowWorldPosition;
#endif
#if defined( USE_SHADOWMAP )
	#if NUM_DIR_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * directionalLightShadows[ i ].shadowNormalBias, 0 );
			vDirectionalShadowCoord[ i ] = directionalShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0
		#pragma unroll_loop_start
		for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
			shadowWorldPosition = worldPosition + vec4( shadowWorldNormal * pointLightShadows[ i ].shadowNormalBias, 0 );
			vPointShadowCoord[ i ] = pointShadowMatrix[ i ] * shadowWorldPosition;
		}
		#pragma unroll_loop_end
	#endif
#endif
#if NUM_SPOT_LIGHT_COORDS > 0
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_COORDS; i ++ ) {
		shadowWorldPosition = worldPosition;
		#if ( defined( USE_SHADOWMAP ) && UNROLLED_LOOP_INDEX < NUM_SPOT_LIGHT_SHADOWS )
			shadowWorldPosition.xyz += shadowWorldNormal * spotLightShadows[ i ].shadowNormalBias;
		#endif
		vSpotLightCoord[ i ] = spotLightMatrix[ i ] * shadowWorldPosition;
	}
	#pragma unroll_loop_end
#endif`,shadowmask_pars_fragment:`float getShadowMask() {
	float shadow = 1.0;
	#ifdef USE_SHADOWMAP
	#if NUM_DIR_LIGHT_SHADOWS > 0
	DirectionalLightShadow directionalLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_DIR_LIGHT_SHADOWS; i ++ ) {
		directionalLight = directionalLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( directionalShadowMap[ i ], directionalLight.shadowMapSize, directionalLight.shadowIntensity, directionalLight.shadowBias, directionalLight.shadowRadius, vDirectionalShadowCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_SPOT_LIGHT_SHADOWS > 0
	SpotLightShadow spotLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_SPOT_LIGHT_SHADOWS; i ++ ) {
		spotLight = spotLightShadows[ i ];
		shadow *= receiveShadow ? getShadow( spotShadowMap[ i ], spotLight.shadowMapSize, spotLight.shadowIntensity, spotLight.shadowBias, spotLight.shadowRadius, vSpotLightCoord[ i ] ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#if NUM_POINT_LIGHT_SHADOWS > 0 && ( defined( SHADOWMAP_TYPE_PCF ) || defined( SHADOWMAP_TYPE_BASIC ) )
	PointLightShadow pointLight;
	#pragma unroll_loop_start
	for ( int i = 0; i < NUM_POINT_LIGHT_SHADOWS; i ++ ) {
		pointLight = pointLightShadows[ i ];
		shadow *= receiveShadow ? getPointShadow( pointShadowMap[ i ], pointLight.shadowMapSize, pointLight.shadowIntensity, pointLight.shadowBias, pointLight.shadowRadius, vPointShadowCoord[ i ], pointLight.shadowCameraNear, pointLight.shadowCameraFar ) : 1.0;
	}
	#pragma unroll_loop_end
	#endif
	#endif
	return shadow;
}`,skinbase_vertex:`#ifdef USE_SKINNING
	mat4 boneMatX = getBoneMatrix( skinIndex.x );
	mat4 boneMatY = getBoneMatrix( skinIndex.y );
	mat4 boneMatZ = getBoneMatrix( skinIndex.z );
	mat4 boneMatW = getBoneMatrix( skinIndex.w );
#endif`,skinning_pars_vertex:`#ifdef USE_SKINNING
	uniform mat4 bindMatrix;
	uniform mat4 bindMatrixInverse;
	uniform highp sampler2D boneTexture;
	mat4 getBoneMatrix( const in float i ) {
		int size = textureSize( boneTexture, 0 ).x;
		int j = int( i ) * 4;
		int x = j % size;
		int y = j / size;
		vec4 v1 = texelFetch( boneTexture, ivec2( x, y ), 0 );
		vec4 v2 = texelFetch( boneTexture, ivec2( x + 1, y ), 0 );
		vec4 v3 = texelFetch( boneTexture, ivec2( x + 2, y ), 0 );
		vec4 v4 = texelFetch( boneTexture, ivec2( x + 3, y ), 0 );
		return mat4( v1, v2, v3, v4 );
	}
#endif`,skinning_vertex:`#ifdef USE_SKINNING
	vec4 skinVertex = bindMatrix * vec4( transformed, 1.0 );
	vec4 skinned = vec4( 0.0 );
	skinned += boneMatX * skinVertex * skinWeight.x;
	skinned += boneMatY * skinVertex * skinWeight.y;
	skinned += boneMatZ * skinVertex * skinWeight.z;
	skinned += boneMatW * skinVertex * skinWeight.w;
	transformed = ( bindMatrixInverse * skinned ).xyz;
#endif`,skinnormal_vertex:`#ifdef USE_SKINNING
	mat4 skinMatrix = mat4( 0.0 );
	skinMatrix += skinWeight.x * boneMatX;
	skinMatrix += skinWeight.y * boneMatY;
	skinMatrix += skinWeight.z * boneMatZ;
	skinMatrix += skinWeight.w * boneMatW;
	skinMatrix = bindMatrixInverse * skinMatrix * bindMatrix;
	objectNormal = vec4( skinMatrix * vec4( objectNormal, 0.0 ) ).xyz;
	#ifdef USE_TANGENT
		objectTangent = vec4( skinMatrix * vec4( objectTangent, 0.0 ) ).xyz;
	#endif
#endif`,specularmap_fragment:`float specularStrength;
#ifdef USE_SPECULARMAP
	vec4 texelSpecular = texture2D( specularMap, vSpecularMapUv );
	specularStrength = texelSpecular.r;
#else
	specularStrength = 1.0;
#endif`,specularmap_pars_fragment:`#ifdef USE_SPECULARMAP
	uniform sampler2D specularMap;
#endif`,tonemapping_fragment:`#if defined( TONE_MAPPING )
	gl_FragColor.rgb = toneMapping( gl_FragColor.rgb );
#endif`,tonemapping_pars_fragment:`#ifndef saturate
#define saturate( a ) clamp( a, 0.0, 1.0 )
#endif
uniform float toneMappingExposure;
vec3 LinearToneMapping( vec3 color ) {
	return saturate( toneMappingExposure * color );
}
vec3 ReinhardToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	return saturate( color / ( vec3( 1.0 ) + color ) );
}
vec3 CineonToneMapping( vec3 color ) {
	color *= toneMappingExposure;
	color = max( vec3( 0.0 ), color - 0.004 );
	return pow( ( color * ( 6.2 * color + 0.5 ) ) / ( color * ( 6.2 * color + 1.7 ) + 0.06 ), vec3( 2.2 ) );
}
vec3 RRTAndODTFit( vec3 v ) {
	vec3 a = v * ( v + 0.0245786 ) - 0.000090537;
	vec3 b = v * ( 0.983729 * v + 0.4329510 ) + 0.238081;
	return a / b;
}
vec3 ACESFilmicToneMapping( vec3 color ) {
	const mat3 ACESInputMat = mat3(
		vec3( 0.59719, 0.07600, 0.02840 ),		vec3( 0.35458, 0.90834, 0.13383 ),
		vec3( 0.04823, 0.01566, 0.83777 )
	);
	const mat3 ACESOutputMat = mat3(
		vec3(  1.60475, -0.10208, -0.00327 ),		vec3( -0.53108,  1.10813, -0.07276 ),
		vec3( -0.07367, -0.00605,  1.07602 )
	);
	color *= toneMappingExposure / 0.6;
	color = ACESInputMat * color;
	color = RRTAndODTFit( color );
	color = ACESOutputMat * color;
	return saturate( color );
}
const mat3 LINEAR_REC2020_TO_LINEAR_SRGB = mat3(
	vec3( 1.6605, - 0.1246, - 0.0182 ),
	vec3( - 0.5876, 1.1329, - 0.1006 ),
	vec3( - 0.0728, - 0.0083, 1.1187 )
);
const mat3 LINEAR_SRGB_TO_LINEAR_REC2020 = mat3(
	vec3( 0.6274, 0.0691, 0.0164 ),
	vec3( 0.3293, 0.9195, 0.0880 ),
	vec3( 0.0433, 0.0113, 0.8956 )
);
vec3 agxDefaultContrastApprox( vec3 x ) {
	vec3 x2 = x * x;
	vec3 x4 = x2 * x2;
	return + 15.5 * x4 * x2
		- 40.14 * x4 * x
		+ 31.96 * x4
		- 6.868 * x2 * x
		+ 0.4298 * x2
		+ 0.1191 * x
		- 0.00232;
}
vec3 AgXToneMapping( vec3 color ) {
	const mat3 AgXInsetMatrix = mat3(
		vec3( 0.856627153315983, 0.137318972929847, 0.11189821299995 ),
		vec3( 0.0951212405381588, 0.761241990602591, 0.0767994186031903 ),
		vec3( 0.0482516061458583, 0.101439036467562, 0.811302368396859 )
	);
	const mat3 AgXOutsetMatrix = mat3(
		vec3( 1.1271005818144368, - 0.1413297634984383, - 0.14132976349843826 ),
		vec3( - 0.11060664309660323, 1.157823702216272, - 0.11060664309660294 ),
		vec3( - 0.016493938717834573, - 0.016493938717834257, 1.2519364065950405 )
	);
	const float AgxMinEv = - 12.47393;	const float AgxMaxEv = 4.026069;
	color *= toneMappingExposure;
	color = LINEAR_SRGB_TO_LINEAR_REC2020 * color;
	color = AgXInsetMatrix * color;
	color = max( color, 1e-10 );	color = log2( color );
	color = ( color - AgxMinEv ) / ( AgxMaxEv - AgxMinEv );
	color = clamp( color, 0.0, 1.0 );
	color = agxDefaultContrastApprox( color );
	color = AgXOutsetMatrix * color;
	color = pow( max( vec3( 0.0 ), color ), vec3( 2.2 ) );
	color = LINEAR_REC2020_TO_LINEAR_SRGB * color;
	color = clamp( color, 0.0, 1.0 );
	return color;
}
vec3 NeutralToneMapping( vec3 color ) {
	const float StartCompression = 0.8 - 0.04;
	const float Desaturation = 0.15;
	color *= toneMappingExposure;
	float x = min( color.r, min( color.g, color.b ) );
	float offset = x < 0.08 ? x - 6.25 * x * x : 0.04;
	color -= offset;
	float peak = max( color.r, max( color.g, color.b ) );
	if ( peak < StartCompression ) return color;
	float d = 1. - StartCompression;
	float newPeak = 1. - d * d / ( peak + d - StartCompression );
	color *= newPeak / peak;
	float g = 1. - 1. / ( Desaturation * ( peak - newPeak ) + 1. );
	return mix( color, vec3( newPeak ), g );
}
vec3 CustomToneMapping( vec3 color ) { return color; }`,transmission_fragment:`#ifdef USE_TRANSMISSION
	material.transmission = transmission;
	material.transmissionAlpha = 1.0;
	material.thickness = thickness;
	material.attenuationDistance = attenuationDistance;
	material.attenuationColor = attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		material.transmission *= texture2D( transmissionMap, vTransmissionMapUv ).r;
	#endif
	#ifdef USE_THICKNESSMAP
		material.thickness *= texture2D( thicknessMap, vThicknessMapUv ).g;
	#endif
	vec3 pos = vWorldPosition;
	vec3 v = normalize( cameraPosition - pos );
	vec3 n = transformNormalByInverseViewMatrix( normal, viewMatrix );
	vec4 transmitted = getIBLVolumeRefraction(
		n, v, material.roughness, material.diffuseContribution, material.specularColorBlended, material.specularF90,
		pos, modelMatrix, viewMatrix, projectionMatrix, material.dispersion, material.ior, material.thickness,
		material.attenuationColor, material.attenuationDistance );
	material.transmissionAlpha = mix( material.transmissionAlpha, transmitted.a, material.transmission );
	totalDiffuse = mix( totalDiffuse, transmitted.rgb, material.transmission );
#endif`,transmission_pars_fragment:`#ifdef USE_TRANSMISSION
	uniform float transmission;
	uniform float thickness;
	uniform float attenuationDistance;
	uniform vec3 attenuationColor;
	#ifdef USE_TRANSMISSIONMAP
		uniform sampler2D transmissionMap;
	#endif
	#ifdef USE_THICKNESSMAP
		uniform sampler2D thicknessMap;
	#endif
	uniform vec2 transmissionSamplerSize;
	uniform sampler2D transmissionSamplerMap;
	uniform mat4 modelMatrix;
	uniform mat4 projectionMatrix;
	varying vec3 vWorldPosition;
	float w0( float a ) {
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - a + 3.0 ) - 3.0 ) + 1.0 );
	}
	float w1( float a ) {
		return ( 1.0 / 6.0 ) * ( a *  a * ( 3.0 * a - 6.0 ) + 4.0 );
	}
	float w2( float a ){
		return ( 1.0 / 6.0 ) * ( a * ( a * ( - 3.0 * a + 3.0 ) + 3.0 ) + 1.0 );
	}
	float w3( float a ) {
		return ( 1.0 / 6.0 ) * ( a * a * a );
	}
	float g0( float a ) {
		return w0( a ) + w1( a );
	}
	float g1( float a ) {
		return w2( a ) + w3( a );
	}
	float h0( float a ) {
		return - 1.0 + w1( a ) / ( w0( a ) + w1( a ) );
	}
	float h1( float a ) {
		return 1.0 + w3( a ) / ( w2( a ) + w3( a ) );
	}
	vec4 bicubic( sampler2D tex, vec2 uv, vec4 texelSize, float lod ) {
		uv = uv * texelSize.zw + 0.5;
		vec2 iuv = floor( uv );
		vec2 fuv = fract( uv );
		float g0x = g0( fuv.x );
		float g1x = g1( fuv.x );
		float h0x = h0( fuv.x );
		float h1x = h1( fuv.x );
		float h0y = h0( fuv.y );
		float h1y = h1( fuv.y );
		vec2 p0 = ( vec2( iuv.x + h0x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p1 = ( vec2( iuv.x + h1x, iuv.y + h0y ) - 0.5 ) * texelSize.xy;
		vec2 p2 = ( vec2( iuv.x + h0x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		vec2 p3 = ( vec2( iuv.x + h1x, iuv.y + h1y ) - 0.5 ) * texelSize.xy;
		return g0( fuv.y ) * ( g0x * textureLod( tex, p0, lod ) + g1x * textureLod( tex, p1, lod ) ) +
			g1( fuv.y ) * ( g0x * textureLod( tex, p2, lod ) + g1x * textureLod( tex, p3, lod ) );
	}
	vec4 textureBicubic( sampler2D sampler, vec2 uv, float lod ) {
		vec2 fLodSize = vec2( textureSize( sampler, int( lod ) ) );
		vec2 cLodSize = vec2( textureSize( sampler, int( lod + 1.0 ) ) );
		vec2 fLodSizeInv = 1.0 / fLodSize;
		vec2 cLodSizeInv = 1.0 / cLodSize;
		vec4 fSample = bicubic( sampler, uv, vec4( fLodSizeInv, fLodSize ), floor( lod ) );
		vec4 cSample = bicubic( sampler, uv, vec4( cLodSizeInv, cLodSize ), ceil( lod ) );
		return mix( fSample, cSample, fract( lod ) );
	}
	vec3 getVolumeTransmissionRay( const in vec3 n, const in vec3 v, const in float thickness, const in float ior, const in mat4 modelMatrix ) {
		vec3 refractionVector = refract( - v, normalize( n ), 1.0 / ior );
		vec3 modelScale;
		modelScale.x = length( vec3( modelMatrix[ 0 ].xyz ) );
		modelScale.y = length( vec3( modelMatrix[ 1 ].xyz ) );
		modelScale.z = length( vec3( modelMatrix[ 2 ].xyz ) );
		return normalize( refractionVector ) * thickness * modelScale;
	}
	float applyIorToRoughness( const in float roughness, const in float ior ) {
		return roughness * clamp( ior * 2.0 - 2.0, 0.0, 1.0 );
	}
	vec4 getTransmissionSample( const in vec2 fragCoord, const in float roughness, const in float ior ) {
		float lod = log2( transmissionSamplerSize.x ) * applyIorToRoughness( roughness, ior );
		return textureBicubic( transmissionSamplerMap, fragCoord.xy, lod );
	}
	vec3 volumeAttenuation( const in float transmissionDistance, const in vec3 attenuationColor, const in float attenuationDistance ) {
		if ( isinf( attenuationDistance ) ) {
			return vec3( 1.0 );
		} else {
			vec3 attenuationCoefficient = -log( attenuationColor ) / attenuationDistance;
			vec3 transmittance = exp( - attenuationCoefficient * transmissionDistance );			return transmittance;
		}
	}
	vec4 getIBLVolumeRefraction( const in vec3 n, const in vec3 v, const in float roughness, const in vec3 diffuseColor,
		const in vec3 specularColor, const in float specularF90, const in vec3 position, const in mat4 modelMatrix,
		const in mat4 viewMatrix, const in mat4 projMatrix, const in float dispersion, const in float ior, const in float thickness,
		const in vec3 attenuationColor, const in float attenuationDistance ) {
		vec4 transmittedLight;
		vec3 transmittance;
		#ifdef USE_DISPERSION
			float halfSpread = ( ior - 1.0 ) * 0.025 * dispersion;
			vec3 iors = vec3( ior - halfSpread, ior, ior + halfSpread );
			for ( int i = 0; i < 3; i ++ ) {
				vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, iors[ i ], modelMatrix );
				vec3 refractedRayExit = position + transmissionRay;
				vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
				vec2 refractionCoords = ndcPos.xy / ndcPos.w;
				refractionCoords += 1.0;
				refractionCoords /= 2.0;
				vec4 transmissionSample = getTransmissionSample( refractionCoords, roughness, iors[ i ] );
				transmittedLight[ i ] = transmissionSample[ i ];
				transmittedLight.a += transmissionSample.a;
				transmittance[ i ] = diffuseColor[ i ] * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance )[ i ];
			}
			transmittedLight.a /= 3.0;
		#else
			vec3 transmissionRay = getVolumeTransmissionRay( n, v, thickness, ior, modelMatrix );
			vec3 refractedRayExit = position + transmissionRay;
			vec4 ndcPos = projMatrix * viewMatrix * vec4( refractedRayExit, 1.0 );
			vec2 refractionCoords = ndcPos.xy / ndcPos.w;
			refractionCoords += 1.0;
			refractionCoords /= 2.0;
			transmittedLight = getTransmissionSample( refractionCoords, roughness, ior );
			transmittance = diffuseColor * volumeAttenuation( length( transmissionRay ), attenuationColor, attenuationDistance );
		#endif
		vec3 attenuatedColor = transmittance * transmittedLight.rgb;
		vec3 F = EnvironmentBRDF( n, v, specularColor, specularF90, roughness );
		float transmittanceFactor = ( transmittance.r + transmittance.g + transmittance.b ) / 3.0;
		return vec4( ( 1.0 - F ) * attenuatedColor, 1.0 - ( 1.0 - transmittedLight.a ) * transmittanceFactor );
	}
#endif`,uv_pars_fragment:`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_SPECULARMAP
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,uv_pars_vertex:`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	varying vec2 vUv;
#endif
#ifdef USE_MAP
	uniform mat3 mapTransform;
	varying vec2 vMapUv;
#endif
#ifdef USE_ALPHAMAP
	uniform mat3 alphaMapTransform;
	varying vec2 vAlphaMapUv;
#endif
#ifdef USE_LIGHTMAP
	uniform mat3 lightMapTransform;
	varying vec2 vLightMapUv;
#endif
#ifdef USE_AOMAP
	uniform mat3 aoMapTransform;
	varying vec2 vAoMapUv;
#endif
#ifdef USE_BUMPMAP
	uniform mat3 bumpMapTransform;
	varying vec2 vBumpMapUv;
#endif
#ifdef USE_NORMALMAP
	uniform mat3 normalMapTransform;
	varying vec2 vNormalMapUv;
#endif
#ifdef USE_DISPLACEMENTMAP
	uniform mat3 displacementMapTransform;
	varying vec2 vDisplacementMapUv;
#endif
#ifdef USE_EMISSIVEMAP
	uniform mat3 emissiveMapTransform;
	varying vec2 vEmissiveMapUv;
#endif
#ifdef USE_METALNESSMAP
	uniform mat3 metalnessMapTransform;
	varying vec2 vMetalnessMapUv;
#endif
#ifdef USE_ROUGHNESSMAP
	uniform mat3 roughnessMapTransform;
	varying vec2 vRoughnessMapUv;
#endif
#ifdef USE_ANISOTROPYMAP
	uniform mat3 anisotropyMapTransform;
	varying vec2 vAnisotropyMapUv;
#endif
#ifdef USE_CLEARCOATMAP
	uniform mat3 clearcoatMapTransform;
	varying vec2 vClearcoatMapUv;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	uniform mat3 clearcoatNormalMapTransform;
	varying vec2 vClearcoatNormalMapUv;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	uniform mat3 clearcoatRoughnessMapTransform;
	varying vec2 vClearcoatRoughnessMapUv;
#endif
#ifdef USE_SHEEN_COLORMAP
	uniform mat3 sheenColorMapTransform;
	varying vec2 vSheenColorMapUv;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	uniform mat3 sheenRoughnessMapTransform;
	varying vec2 vSheenRoughnessMapUv;
#endif
#ifdef USE_IRIDESCENCEMAP
	uniform mat3 iridescenceMapTransform;
	varying vec2 vIridescenceMapUv;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	uniform mat3 iridescenceThicknessMapTransform;
	varying vec2 vIridescenceThicknessMapUv;
#endif
#ifdef USE_SPECULARMAP
	uniform mat3 specularMapTransform;
	varying vec2 vSpecularMapUv;
#endif
#ifdef USE_SPECULAR_COLORMAP
	uniform mat3 specularColorMapTransform;
	varying vec2 vSpecularColorMapUv;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	uniform mat3 specularIntensityMapTransform;
	varying vec2 vSpecularIntensityMapUv;
#endif
#ifdef USE_TRANSMISSIONMAP
	uniform mat3 transmissionMapTransform;
	varying vec2 vTransmissionMapUv;
#endif
#ifdef USE_THICKNESSMAP
	uniform mat3 thicknessMapTransform;
	varying vec2 vThicknessMapUv;
#endif`,uv_vertex:`#if defined( USE_UV ) || defined( USE_ANISOTROPY )
	vUv = vec3( uv, 1 ).xy;
#endif
#ifdef USE_MAP
	vMapUv = ( mapTransform * vec3( MAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ALPHAMAP
	vAlphaMapUv = ( alphaMapTransform * vec3( ALPHAMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_LIGHTMAP
	vLightMapUv = ( lightMapTransform * vec3( LIGHTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_AOMAP
	vAoMapUv = ( aoMapTransform * vec3( AOMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_BUMPMAP
	vBumpMapUv = ( bumpMapTransform * vec3( BUMPMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_NORMALMAP
	vNormalMapUv = ( normalMapTransform * vec3( NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_DISPLACEMENTMAP
	vDisplacementMapUv = ( displacementMapTransform * vec3( DISPLACEMENTMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_EMISSIVEMAP
	vEmissiveMapUv = ( emissiveMapTransform * vec3( EMISSIVEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_METALNESSMAP
	vMetalnessMapUv = ( metalnessMapTransform * vec3( METALNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ROUGHNESSMAP
	vRoughnessMapUv = ( roughnessMapTransform * vec3( ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_ANISOTROPYMAP
	vAnisotropyMapUv = ( anisotropyMapTransform * vec3( ANISOTROPYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOATMAP
	vClearcoatMapUv = ( clearcoatMapTransform * vec3( CLEARCOATMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_NORMALMAP
	vClearcoatNormalMapUv = ( clearcoatNormalMapTransform * vec3( CLEARCOAT_NORMALMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_CLEARCOAT_ROUGHNESSMAP
	vClearcoatRoughnessMapUv = ( clearcoatRoughnessMapTransform * vec3( CLEARCOAT_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCEMAP
	vIridescenceMapUv = ( iridescenceMapTransform * vec3( IRIDESCENCEMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_IRIDESCENCE_THICKNESSMAP
	vIridescenceThicknessMapUv = ( iridescenceThicknessMapTransform * vec3( IRIDESCENCE_THICKNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_COLORMAP
	vSheenColorMapUv = ( sheenColorMapTransform * vec3( SHEEN_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SHEEN_ROUGHNESSMAP
	vSheenRoughnessMapUv = ( sheenRoughnessMapTransform * vec3( SHEEN_ROUGHNESSMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULARMAP
	vSpecularMapUv = ( specularMapTransform * vec3( SPECULARMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_COLORMAP
	vSpecularColorMapUv = ( specularColorMapTransform * vec3( SPECULAR_COLORMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_SPECULAR_INTENSITYMAP
	vSpecularIntensityMapUv = ( specularIntensityMapTransform * vec3( SPECULAR_INTENSITYMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_TRANSMISSIONMAP
	vTransmissionMapUv = ( transmissionMapTransform * vec3( TRANSMISSIONMAP_UV, 1 ) ).xy;
#endif
#ifdef USE_THICKNESSMAP
	vThicknessMapUv = ( thicknessMapTransform * vec3( THICKNESSMAP_UV, 1 ) ).xy;
#endif`,worldpos_vertex:`#if defined( USE_ENVMAP ) || defined( DISTANCE ) || defined ( USE_SHADOWMAP ) || defined ( USE_TRANSMISSION ) || NUM_SPOT_LIGHT_COORDS > 0
	vec4 worldPosition = vec4( transformed, 1.0 );
	#ifdef USE_BATCHING
		worldPosition = batchingMatrix * worldPosition;
	#endif
	#ifdef USE_INSTANCING
		worldPosition = instanceMatrix * worldPosition;
	#endif
	worldPosition = modelMatrix * worldPosition;
#endif`,background_vert:`varying vec2 vUv;
uniform mat3 uvTransform;
void main() {
	vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	gl_Position = vec4( position.xy, 1.0, 1.0 );
}`,background_frag:`uniform sampler2D t2D;
uniform float backgroundIntensity;
varying vec2 vUv;
void main() {
	vec4 texColor = texture2D( t2D, vUv );
	#ifdef DECODE_VIDEO_TEXTURE
		texColor = vec4( mix( pow( texColor.rgb * 0.9478672986 + vec3( 0.0521327014 ), vec3( 2.4 ) ), texColor.rgb * 0.0773993808, vec3( lessThanEqual( texColor.rgb, vec3( 0.04045 ) ) ) ), texColor.w );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,backgroundCube_vert:`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,backgroundCube_frag:`#ifdef ENVMAP_TYPE_CUBE
	uniform samplerCube envMap;
#elif defined( ENVMAP_TYPE_CUBE_UV )
	uniform sampler2D envMap;
#endif
uniform float backgroundBlurriness;
uniform float backgroundIntensity;
uniform mat3 backgroundRotation;
varying vec3 vWorldDirection;
#include <cube_uv_reflection_fragment>
void main() {
	#ifdef ENVMAP_TYPE_CUBE
		vec4 texColor = textureCube( envMap, backgroundRotation * vWorldDirection );
	#elif defined( ENVMAP_TYPE_CUBE_UV )
		vec4 texColor = textureCubeUV( envMap, backgroundRotation * vWorldDirection, backgroundBlurriness );
	#else
		vec4 texColor = vec4( 0.0, 0.0, 0.0, 1.0 );
	#endif
	texColor.rgb *= backgroundIntensity;
	gl_FragColor = texColor;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,cube_vert:`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
	gl_Position.z = gl_Position.w;
}`,cube_frag:`uniform samplerCube tCube;
uniform float tFlip;
uniform float opacity;
varying vec3 vWorldDirection;
void main() {
	vec4 texColor = textureCube( tCube, vec3( tFlip * vWorldDirection.x, vWorldDirection.yz ) );
	gl_FragColor = texColor;
	gl_FragColor.a *= opacity;
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,depth_vert:`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
varying vec2 vHighPrecisionZW;
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vHighPrecisionZW = gl_Position.zw;
}`,depth_frag:`#if DEPTH_PACKING == 3200
	uniform float opacity;
#endif
#include <common>
#include <packing>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
varying vec2 vHighPrecisionZW;
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#if DEPTH_PACKING == 3200
		diffuseColor.a = opacity;
	#endif
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <logdepthbuf_fragment>
	#ifdef USE_REVERSED_DEPTH_BUFFER
		float fragCoordZ = vHighPrecisionZW[ 0 ] / vHighPrecisionZW[ 1 ];
	#else
		float fragCoordZ = 0.5 * vHighPrecisionZW[ 0 ] / vHighPrecisionZW[ 1 ] + 0.5;
	#endif
	#if DEPTH_PACKING == 3200
		gl_FragColor = vec4( vec3( 1.0 - fragCoordZ ), opacity );
	#elif DEPTH_PACKING == 3201
		gl_FragColor = packDepthToRGBA( fragCoordZ );
	#elif DEPTH_PACKING == 3202
		gl_FragColor = vec4( packDepthToRGB( fragCoordZ ), 1.0 );
	#elif DEPTH_PACKING == 3203
		gl_FragColor = vec4( packDepthToRG( fragCoordZ ), 0.0, 1.0 );
	#endif
}`,distance_vert:`#define DISTANCE
varying vec3 vWorldPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <skinbase_vertex>
	#include <morphinstance_vertex>
	#ifdef USE_DISPLACEMENTMAP
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <worldpos_vertex>
	#include <clipping_planes_vertex>
	vWorldPosition = worldPosition.xyz;
}`,distance_frag:`#define DISTANCE
uniform vec3 referencePosition;
uniform float nearDistance;
uniform float farDistance;
varying vec3 vWorldPosition;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 1.0 );
	#include <clipping_planes_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	float dist = length( vWorldPosition - referencePosition );
	dist = ( dist - nearDistance ) / ( farDistance - nearDistance );
	dist = saturate( dist );
	gl_FragColor = vec4( dist, 0.0, 0.0, 1.0 );
}`,equirect_vert:`varying vec3 vWorldDirection;
#include <common>
void main() {
	vWorldDirection = transformDirection( position, modelMatrix );
	#include <begin_vertex>
	#include <project_vertex>
}`,equirect_frag:`uniform sampler2D tEquirect;
varying vec3 vWorldDirection;
#include <common>
void main() {
	vec3 direction = normalize( vWorldDirection );
	vec2 sampleUV = equirectUv( direction );
	gl_FragColor = texture2D( tEquirect, sampleUV );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
}`,linedashed_vert:`uniform float scale;
attribute float lineDistance;
varying float vLineDistance;
#include <common>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	vLineDistance = scale * lineDistance;
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,linedashed_frag:`uniform vec3 diffuse;
uniform float opacity;
uniform float dashSize;
uniform float totalSize;
varying float vLineDistance;
#include <common>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	if ( mod( vLineDistance, totalSize ) > dashSize ) {
		discard;
	}
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,meshbasic_vert:`#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#if defined ( USE_ENVMAP ) || defined ( USE_SKINNING )
		#include <beginnormal_vertex>
		#include <morphnormal_vertex>
		#include <skinbase_vertex>
		#include <skinnormal_vertex>
		#include <defaultnormal_vertex>
	#endif
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <fog_vertex>
}`,meshbasic_frag:`uniform vec3 diffuse;
uniform float opacity;
#ifndef FLAT_SHADED
	varying vec3 vNormal;
#endif
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <fog_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	#ifdef USE_LIGHTMAP
		vec4 lightMapTexel = texture2D( lightMap, vLightMapUv );
		reflectedLight.indirectDiffuse += lightMapTexel.rgb * lightMapIntensity * RECIPROCAL_PI;
	#else
		reflectedLight.indirectDiffuse += vec3( 1.0 );
	#endif
	#include <aomap_fragment>
	reflectedLight.indirectDiffuse *= diffuseColor.rgb;
	vec3 outgoingLight = reflectedLight.indirectDiffuse;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,meshlambert_vert:`#define LAMBERT
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,meshlambert_frag:`#define LAMBERT
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <cube_uv_reflection_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_lambert_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_lambert_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,meshmatcap_vert:`#define MATCAP
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <color_pars_vertex>
#include <displacementmap_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
	vViewPosition = - mvPosition.xyz;
}`,meshmatcap_frag:`#define MATCAP
uniform vec3 diffuse;
uniform float opacity;
uniform sampler2D matcap;
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	vec3 viewDir = normalize( vViewPosition );
	vec3 x = normalize( vec3( viewDir.z, 0.0, - viewDir.x ) );
	vec3 y = cross( viewDir, x );
	vec2 uv = vec2( dot( x, normal ), dot( y, normal ) ) * 0.495 + 0.5;
	#ifdef USE_MATCAP
		vec4 matcapColor = texture2D( matcap, uv );
	#else
		vec4 matcapColor = vec4( vec3( mix( 0.2, 0.8, uv.y ) ), 1.0 );
	#endif
	vec3 outgoingLight = diffuseColor.rgb * matcapColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,meshnormal_vert:`#define NORMAL
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	vViewPosition = - mvPosition.xyz;
#endif
}`,meshnormal_frag:`#define NORMAL
uniform float opacity;
#if defined( FLAT_SHADED ) || defined( USE_BUMPMAP ) || defined( USE_NORMALMAP_TANGENTSPACE )
	varying vec3 vViewPosition;
#endif
#include <uv_pars_fragment>
#include <normal_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( 0.0, 0.0, 0.0, opacity );
	#include <clipping_planes_fragment>
	#include <logdepthbuf_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	gl_FragColor = vec4( normalize( normal ) * 0.5 + 0.5, diffuseColor.a );
	#ifdef OPAQUE
		gl_FragColor.a = 1.0;
	#endif
}`,meshphong_vert:`#define PHONG
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <envmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <envmap_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,meshphong_frag:`#define PHONG
uniform vec3 diffuse;
uniform vec3 emissive;
uniform vec3 specular;
uniform float shininess;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <cube_uv_reflection_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_phong_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <specularmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <specularmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_phong_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + reflectedLight.directSpecular + reflectedLight.indirectSpecular + totalEmissiveRadiance;
	#include <envmap_fragment>
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,meshphysical_vert:`#define STANDARD
varying vec3 vViewPosition;
#ifdef USE_TRANSMISSION
	varying vec3 vWorldPosition;
#endif
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
#ifdef USE_TRANSMISSION
	vWorldPosition = worldPosition.xyz;
#endif
}`,meshphysical_frag:`#define STANDARD
#ifdef PHYSICAL
	#define IOR
	#define USE_SPECULAR
#endif
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float roughness;
uniform float metalness;
uniform float opacity;
#ifdef IOR
	uniform float ior;
#endif
#ifdef USE_SPECULAR
	uniform float specularIntensity;
	uniform vec3 specularColor;
	#ifdef USE_SPECULAR_COLORMAP
		uniform sampler2D specularColorMap;
	#endif
	#ifdef USE_SPECULAR_INTENSITYMAP
		uniform sampler2D specularIntensityMap;
	#endif
#endif
#ifdef USE_CLEARCOAT
	uniform float clearcoat;
	uniform float clearcoatRoughness;
#endif
#ifdef USE_DISPERSION
	uniform float dispersion;
#endif
#ifdef USE_IRIDESCENCE
	uniform float iridescence;
	uniform float iridescenceIOR;
	uniform float iridescenceThicknessMinimum;
	uniform float iridescenceThicknessMaximum;
#endif
#ifdef USE_SHEEN
	uniform vec3 sheenColor;
	uniform float sheenRoughness;
	#ifdef USE_SHEEN_COLORMAP
		uniform sampler2D sheenColorMap;
	#endif
	#ifdef USE_SHEEN_ROUGHNESSMAP
		uniform sampler2D sheenRoughnessMap;
	#endif
#endif
#ifdef USE_ANISOTROPY
	uniform vec2 anisotropyVector;
	#ifdef USE_ANISOTROPYMAP
		uniform sampler2D anisotropyMap;
	#endif
#endif
varying vec3 vViewPosition;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <iridescence_fragment>
#include <cube_uv_reflection_fragment>
#include <envmap_common_pars_fragment>
#include <envmap_physical_pars_fragment>
#include <fog_pars_fragment>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_physical_pars_fragment>
#include <transmission_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <clearcoat_pars_fragment>
#include <iridescence_pars_fragment>
#include <roughnessmap_pars_fragment>
#include <metalnessmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <roughnessmap_fragment>
	#include <metalnessmap_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <clearcoat_normal_fragment_begin>
	#include <clearcoat_normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_physical_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 totalDiffuse = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse;
	vec3 totalSpecular = reflectedLight.directSpecular + reflectedLight.indirectSpecular;
	#include <transmission_fragment>
	vec3 outgoingLight = totalDiffuse + totalSpecular + totalEmissiveRadiance;
	#ifdef USE_SHEEN
 
		outgoingLight = outgoingLight + sheenSpecularDirect + sheenSpecularIndirect;
 
 	#endif
	#ifdef USE_CLEARCOAT
		float dotNVcc = saturate( dot( geometryClearcoatNormal, geometryViewDir ) );
		vec3 Fcc = F_Schlick( material.clearcoatF0, material.clearcoatF90, dotNVcc );
		outgoingLight = outgoingLight * ( 1.0 - material.clearcoat * Fcc ) + ( clearcoatSpecularDirect + clearcoatSpecularIndirect ) * material.clearcoat;
	#endif
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,meshtoon_vert:`#define TOON
varying vec3 vViewPosition;
#include <common>
#include <batching_pars_vertex>
#include <uv_pars_vertex>
#include <displacementmap_pars_vertex>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <normal_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <shadowmap_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <normal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <displacementmap_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	vViewPosition = - mvPosition.xyz;
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,meshtoon_frag:`#define TOON
uniform vec3 diffuse;
uniform vec3 emissive;
uniform float opacity;
#include <common>
#include <dithering_pars_fragment>
#include <color_pars_fragment>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <aomap_pars_fragment>
#include <lightmap_pars_fragment>
#include <emissivemap_pars_fragment>
#include <gradientmap_pars_fragment>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <normal_pars_fragment>
#include <lights_toon_pars_fragment>
#include <shadowmap_pars_fragment>
#include <bumpmap_pars_fragment>
#include <normalmap_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	ReflectedLight reflectedLight = ReflectedLight( vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ), vec3( 0.0 ) );
	vec3 totalEmissiveRadiance = emissive;
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <color_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	#include <normal_fragment_begin>
	#include <normal_fragment_maps>
	#include <emissivemap_fragment>
	#include <lights_toon_fragment>
	#include <lights_fragment_begin>
	#include <lights_fragment_maps>
	#include <lights_fragment_end>
	#include <aomap_fragment>
	vec3 outgoingLight = reflectedLight.directDiffuse + reflectedLight.indirectDiffuse + totalEmissiveRadiance;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
	#include <dithering_fragment>
}`,points_vert:`uniform float size;
uniform float scale;
#include <common>
#include <color_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
#ifdef USE_POINTS_UV
	varying vec2 vUv;
	uniform mat3 uvTransform;
#endif
void main() {
	#ifdef USE_POINTS_UV
		vUv = ( uvTransform * vec3( uv, 1 ) ).xy;
	#endif
	#include <color_vertex>
	#include <morphinstance_vertex>
	#include <morphcolor_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <project_vertex>
	gl_PointSize = size;
	#ifdef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) gl_PointSize *= ( scale / - mvPosition.z );
	#endif
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <worldpos_vertex>
	#include <fog_vertex>
}`,points_frag:`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <color_pars_fragment>
#include <map_particle_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_particle_fragment>
	#include <color_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,shadow_vert:`#include <common>
#include <batching_pars_vertex>
#include <fog_pars_vertex>
#include <morphtarget_pars_vertex>
#include <skinning_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <shadowmap_pars_vertex>
void main() {
	#include <batching_vertex>
	#include <beginnormal_vertex>
	#include <morphinstance_vertex>
	#include <morphnormal_vertex>
	#include <skinbase_vertex>
	#include <skinnormal_vertex>
	#include <defaultnormal_vertex>
	#include <begin_vertex>
	#include <morphtarget_vertex>
	#include <skinning_vertex>
	#include <project_vertex>
	#include <logdepthbuf_vertex>
	#include <worldpos_vertex>
	#include <shadowmap_vertex>
	#include <fog_vertex>
}`,shadow_frag:`uniform vec3 color;
uniform float opacity;
#include <common>
#include <fog_pars_fragment>
#include <bsdfs>
#include <lights_pars_begin>
#include <logdepthbuf_pars_fragment>
#include <shadowmap_pars_fragment>
#include <shadowmask_pars_fragment>
void main() {
	#include <logdepthbuf_fragment>
	gl_FragColor = vec4( color, opacity * ( 1.0 - getShadowMask() ) );
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
	#include <premultiplied_alpha_fragment>
}`,sprite_vert:`uniform float rotation;
uniform vec2 center;
#include <common>
#include <uv_pars_vertex>
#include <fog_pars_vertex>
#include <logdepthbuf_pars_vertex>
#include <clipping_planes_pars_vertex>
void main() {
	#include <uv_vertex>
	vec4 mvPosition = modelViewMatrix[ 3 ];
	vec2 scale = vec2( length( modelMatrix[ 0 ].xyz ), length( modelMatrix[ 1 ].xyz ) );
	#ifndef USE_SIZEATTENUATION
		bool isPerspective = isPerspectiveMatrix( projectionMatrix );
		if ( isPerspective ) scale *= - mvPosition.z;
	#endif
	vec2 alignedPosition = ( position.xy - ( center - vec2( 0.5 ) ) ) * scale;
	vec2 rotatedPosition;
	rotatedPosition.x = cos( rotation ) * alignedPosition.x - sin( rotation ) * alignedPosition.y;
	rotatedPosition.y = sin( rotation ) * alignedPosition.x + cos( rotation ) * alignedPosition.y;
	mvPosition.xy += rotatedPosition;
	gl_Position = projectionMatrix * mvPosition;
	#include <logdepthbuf_vertex>
	#include <clipping_planes_vertex>
	#include <fog_vertex>
}`,sprite_frag:`uniform vec3 diffuse;
uniform float opacity;
#include <common>
#include <uv_pars_fragment>
#include <map_pars_fragment>
#include <alphamap_pars_fragment>
#include <alphatest_pars_fragment>
#include <alphahash_pars_fragment>
#include <fog_pars_fragment>
#include <logdepthbuf_pars_fragment>
#include <clipping_planes_pars_fragment>
void main() {
	vec4 diffuseColor = vec4( diffuse, opacity );
	#include <clipping_planes_fragment>
	vec3 outgoingLight = vec3( 0.0 );
	#include <logdepthbuf_fragment>
	#include <map_fragment>
	#include <alphamap_fragment>
	#include <alphatest_fragment>
	#include <alphahash_fragment>
	outgoingLight = diffuseColor.rgb;
	#include <opaque_fragment>
	#include <tonemapping_fragment>
	#include <colorspace_fragment>
	#include <fog_fragment>
}`},$={common:{diffuse:{value:new ym(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new Q},alphaMap:{value:null},alphaMapTransform:{value:new Q},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new Q}},envmap:{envMap:{value:null},envMapRotation:{value:new Q},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98},dfgLUT:{value:null}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new Q}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new Q}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new Q},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new Q},normalScale:{value:new mp(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new Q},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new Q}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new Q}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new Q}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new ym(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null},probesSH:{value:null},probesMin:{value:new Z},probesMax:{value:new Z},probesResolution:{value:new Z}},points:{diffuse:{value:new ym(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new Q},alphaTest:{value:0},uvTransform:{value:new Q}},sprite:{diffuse:{value:new ym(16777215)},opacity:{value:1},center:{value:new mp(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new Q},alphaMap:{value:null},alphaMapTransform:{value:new Q},alphaTest:{value:0}}},O_={basic:{uniforms:gg([$.common,$.specularmap,$.envmap,$.aomap,$.lightmap,$.fog]),vertexShader:D_.meshbasic_vert,fragmentShader:D_.meshbasic_frag},lambert:{uniforms:gg([$.common,$.specularmap,$.envmap,$.aomap,$.lightmap,$.emissivemap,$.bumpmap,$.normalmap,$.displacementmap,$.fog,$.lights,{emissive:{value:new ym(0)},envMapIntensity:{value:1}}]),vertexShader:D_.meshlambert_vert,fragmentShader:D_.meshlambert_frag},phong:{uniforms:gg([$.common,$.specularmap,$.envmap,$.aomap,$.lightmap,$.emissivemap,$.bumpmap,$.normalmap,$.displacementmap,$.fog,$.lights,{emissive:{value:new ym(0)},specular:{value:new ym(1118481)},shininess:{value:30},envMapIntensity:{value:1}}]),vertexShader:D_.meshphong_vert,fragmentShader:D_.meshphong_frag},standard:{uniforms:gg([$.common,$.envmap,$.aomap,$.lightmap,$.emissivemap,$.bumpmap,$.normalmap,$.displacementmap,$.roughnessmap,$.metalnessmap,$.fog,$.lights,{emissive:{value:new ym(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:D_.meshphysical_vert,fragmentShader:D_.meshphysical_frag},toon:{uniforms:gg([$.common,$.aomap,$.lightmap,$.emissivemap,$.bumpmap,$.normalmap,$.displacementmap,$.gradientmap,$.fog,$.lights,{emissive:{value:new ym(0)}}]),vertexShader:D_.meshtoon_vert,fragmentShader:D_.meshtoon_frag},matcap:{uniforms:gg([$.common,$.bumpmap,$.normalmap,$.displacementmap,$.fog,{matcap:{value:null}}]),vertexShader:D_.meshmatcap_vert,fragmentShader:D_.meshmatcap_frag},points:{uniforms:gg([$.points,$.fog]),vertexShader:D_.points_vert,fragmentShader:D_.points_frag},dashed:{uniforms:gg([$.common,$.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:D_.linedashed_vert,fragmentShader:D_.linedashed_frag},depth:{uniforms:gg([$.common,$.displacementmap]),vertexShader:D_.depth_vert,fragmentShader:D_.depth_frag},normal:{uniforms:gg([$.common,$.bumpmap,$.normalmap,$.displacementmap,{opacity:{value:1}}]),vertexShader:D_.meshnormal_vert,fragmentShader:D_.meshnormal_frag},sprite:{uniforms:gg([$.sprite,$.fog]),vertexShader:D_.sprite_vert,fragmentShader:D_.sprite_frag},background:{uniforms:{uvTransform:{value:new Q},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:D_.background_vert,fragmentShader:D_.background_frag},backgroundCube:{uniforms:{envMap:{value:null},backgroundBlurriness:{value:0},backgroundIntensity:{value:1},backgroundRotation:{value:new Q}},vertexShader:D_.backgroundCube_vert,fragmentShader:D_.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:D_.cube_vert,fragmentShader:D_.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:D_.equirect_vert,fragmentShader:D_.equirect_frag},distance:{uniforms:gg([$.common,$.displacementmap,{referencePosition:{value:new Z},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:D_.distance_vert,fragmentShader:D_.distance_frag},shadow:{uniforms:gg([$.lights,$.fog,{color:{value:new ym(0)},opacity:{value:1}}]),vertexShader:D_.shadow_vert,fragmentShader:D_.shadow_frag}};O_.physical={uniforms:gg([O_.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new Q},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new Q},clearcoatNormalScale:{value:new mp(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new Q},dispersion:{value:0},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new Q},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new Q},sheen:{value:0},sheenColor:{value:new ym(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new Q},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new Q},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new Q},transmissionSamplerSize:{value:new mp},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new Q},attenuationDistance:{value:0},attenuationColor:{value:new ym(0)},specularColor:{value:new ym(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new Q},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new Q},anisotropyVector:{value:new mp},anisotropyMap:{value:null},anisotropyMapTransform:{value:new Q}}]),vertexShader:D_.meshphysical_vert,fragmentShader:D_.meshphysical_frag};var k_={r:0,b:0,g:0},A_=new Rp,j_=new Q;j_.set(-1,0,0,0,1,0,0,0,1);function M_(e,t,n,r,i,a){let o=new ym(0),s=i===!0?0:1,c,l,u=null,d=0,f=null;function p(e){let n=e.isScene===!0?e.background:null;if(n&&n.isTexture){let r=e.backgroundBlurriness>0;n=t.get(n,r)}return n}function m(t){let r=!1,i=p(t);i===null?g(o,s):i&&i.isColor&&(g(i,1),r=!0);let c=e.xr.getEnvironmentBlendMode();c===`additive`?n.buffers.color.setClear(0,0,0,1,a):c===`alpha-blend`&&n.buffers.color.setClear(0,0,0,0,a),(e.autoClear||r)&&(n.buffers.depth.setTest(!0),n.buffers.depth.setMask(!0),n.buffers.color.setMask(!0),e.clear(e.autoClearColor,e.autoClearDepth,e.autoClearStencil))}function h(t,n){let i=p(n);i&&(i.isCubeTexture||i.mapping===306)?(l===void 0&&(l=new Rh(new pg(1,1,1),new Cg({name:`BackgroundCubeMaterial`,uniforms:hg(O_.backgroundCube.uniforms),vertexShader:O_.backgroundCube.vertexShader,fragmentShader:O_.backgroundCube.fragmentShader,side:1,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),l.geometry.deleteAttribute(`normal`),l.geometry.deleteAttribute(`uv`),l.onBeforeRender=function(e,t,n){this.matrixWorld.copyPosition(n.matrixWorld)},Object.defineProperty(l.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),r.update(l)),l.material.uniforms.envMap.value=i,l.material.uniforms.backgroundBlurriness.value=n.backgroundBlurriness,l.material.uniforms.backgroundIntensity.value=n.backgroundIntensity,l.material.uniforms.backgroundRotation.value.setFromMatrix4(A_.makeRotationFromEuler(n.backgroundRotation)).transpose(),i.isCubeTexture&&i.isRenderTargetTexture===!1&&l.material.uniforms.backgroundRotation.value.premultiply(j_),l.material.toneMapped=Sp.getTransfer(i.colorSpace)!==Uf,(u!==i||d!==i.version||f!==e.toneMapping)&&(l.material.needsUpdate=!0,u=i,d=i.version,f=e.toneMapping),l.layers.enableAll(),t.unshift(l,l.geometry,l.material,0,0,null)):i&&i.isTexture&&(c===void 0&&(c=new Rh(new mg(2,2),new Cg({name:`BackgroundMaterial`,uniforms:hg(O_.background.uniforms),vertexShader:O_.background.vertexShader,fragmentShader:O_.background.fragmentShader,side:0,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),c.geometry.deleteAttribute(`normal`),Object.defineProperty(c.material,"map",{get:function(){return this.uniforms.t2D.value}}),r.update(c)),c.material.uniforms.t2D.value=i,c.material.uniforms.backgroundIntensity.value=n.backgroundIntensity,c.material.toneMapped=Sp.getTransfer(i.colorSpace)!==Uf,i.matrixAutoUpdate===!0&&i.updateMatrix(),c.material.uniforms.uvTransform.value.copy(i.matrix),(u!==i||d!==i.version||f!==e.toneMapping)&&(c.material.needsUpdate=!0,u=i,d=i.version,f=e.toneMapping),c.layers.enableAll(),t.unshift(c,c.geometry,c.material,0,0,null))}function g(t,r){t.getRGB(k_,yg(e)),n.buffers.color.setClear(k_.r,k_.g,k_.b,r,a)}function _(){l!==void 0&&(l.geometry.dispose(),l.material.dispose(),l=void 0),c!==void 0&&(c.geometry.dispose(),c.material.dispose(),c=void 0)}return{getClearColor:function(){return o},setClearColor:function(e,t=1){o.set(e),s=t,g(o,s)},getClearAlpha:function(){return s},setClearAlpha:function(e){s=e,g(o,s)},render:m,addToRenderList:h,dispose:_}}function N_(e,t){let n=e.getParameter(e.MAX_VERTEX_ATTRIBS),r={},i=f(null),a=i,o=!1;function s(n,r,i,s,c){let u=!1,f=d(n,s,i,r);a!==f&&(a=f,l(a.object)),u=p(n,s,i,c),u&&m(n,s,i,c),c!==null&&t.update(c,e.ELEMENT_ARRAY_BUFFER),(u||o)&&(o=!1,b(n,r,i,s),c!==null&&e.bindBuffer(e.ELEMENT_ARRAY_BUFFER,t.get(c).buffer))}function c(){return e.createVertexArray()}function l(t){return e.bindVertexArray(t)}function u(t){return e.deleteVertexArray(t)}function d(e,t,n,i){let a=i.wireframe===!0,o=r[t.id];o===void 0&&(o={},r[t.id]=o);let s=e.isInstancedMesh===!0?e.id:0,l=o[s];l===void 0&&(l={},o[s]=l);let u=l[n.id];u===void 0&&(u={},l[n.id]=u);let d=u[a];return d===void 0&&(d=f(c()),u[a]=d),d}function f(e){let t=[],r=[],i=[];for(let e=0;e<n;e++)t[e]=0,r[e]=0,i[e]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:t,enabledAttributes:r,attributeDivisors:i,object:e,attributes:{},index:null}}function p(e,t,n,r){let i=a.attributes,o=t.attributes,s=0,c=n.getAttributes();for(let t in c)if(c[t].location>=0){let n=i[t],r=o[t];if(r===void 0&&(t===`instanceMatrix`&&e.instanceMatrix&&(r=e.instanceMatrix),t===`instanceColor`&&e.instanceColor&&(r=e.instanceColor)),n===void 0||n.attribute!==r||r&&n.data!==r.data)return!0;s++}return a.attributesNum!==s||a.index!==r}function m(e,t,n,r){let i={},o=t.attributes,s=0,c=n.getAttributes();for(let t in c)if(c[t].location>=0){let n=o[t];n===void 0&&(t===`instanceMatrix`&&e.instanceMatrix&&(n=e.instanceMatrix),t===`instanceColor`&&e.instanceColor&&(n=e.instanceColor));let r={};r.attribute=n,n&&n.data&&(r.data=n.data),i[t]=r,s++}a.attributes=i,a.attributesNum=s,a.index=r}function h(){let e=a.newAttributes;for(let t=0,n=e.length;t<n;t++)e[t]=0}function g(e){_(e,0)}function _(t,n){let r=a.newAttributes,i=a.enabledAttributes,o=a.attributeDivisors;r[t]=1,i[t]===0&&(e.enableVertexAttribArray(t),i[t]=1),o[t]!==n&&(e.vertexAttribDivisor(t,n),o[t]=n)}function v(){let t=a.newAttributes,n=a.enabledAttributes;for(let r=0,i=n.length;r<i;r++)n[r]!==t[r]&&(e.disableVertexAttribArray(r),n[r]=0)}function y(t,n,r,i,a,o,s){s===!0?e.vertexAttribIPointer(t,n,r,a,o):e.vertexAttribPointer(t,n,r,i,a,o)}function b(n,r,i,a){h();let o=a.attributes,s=i.getAttributes(),c=r.defaultAttributeValues;for(let r in s){let i=s[r];if(i.location>=0){let s=o[r];if(s===void 0&&(r===`instanceMatrix`&&n.instanceMatrix&&(s=n.instanceMatrix),r===`instanceColor`&&n.instanceColor&&(s=n.instanceColor)),s!==void 0){let r=s.normalized,o=s.itemSize,c=t.get(s);if(c===void 0)continue;let l=c.buffer,u=c.type,d=c.bytesPerElement,f=u===e.INT||u===e.UNSIGNED_INT||s.gpuType===1013;if(s.isInterleavedBufferAttribute){let t=s.data,c=t.stride,p=s.offset;if(t.isInstancedInterleavedBuffer){for(let e=0;e<i.locationSize;e++)_(i.location+e,t.meshPerAttribute);n.isInstancedMesh!==!0&&a._maxInstanceCount===void 0&&(a._maxInstanceCount=t.meshPerAttribute*t.count)}else for(let e=0;e<i.locationSize;e++)g(i.location+e);e.bindBuffer(e.ARRAY_BUFFER,l);for(let e=0;e<i.locationSize;e++)y(i.location+e,o/i.locationSize,u,r,c*d,(p+o/i.locationSize*e)*d,f)}else{if(s.isInstancedBufferAttribute){for(let e=0;e<i.locationSize;e++)_(i.location+e,s.meshPerAttribute);n.isInstancedMesh!==!0&&a._maxInstanceCount===void 0&&(a._maxInstanceCount=s.meshPerAttribute*s.count)}else for(let e=0;e<i.locationSize;e++)g(i.location+e);e.bindBuffer(e.ARRAY_BUFFER,l);for(let e=0;e<i.locationSize;e++)y(i.location+e,o/i.locationSize,u,r,o*d,o/i.locationSize*e*d,f)}}else if(c!==void 0){let t=c[r];if(t!==void 0)switch(t.length){case 2:e.vertexAttrib2fv(i.location,t);break;case 3:e.vertexAttrib3fv(i.location,t);break;case 4:e.vertexAttrib4fv(i.location,t);break;default:e.vertexAttrib1fv(i.location,t)}}}}v()}function x(){T();for(let e in r){let t=r[e];for(let e in t){let n=t[e];for(let e in n){let t=n[e];for(let e in t)u(t[e].object),delete t[e];delete n[e]}}delete r[e]}}function S(e){if(r[e.id]===void 0)return;let t=r[e.id];for(let e in t){let n=t[e];for(let e in n){let t=n[e];for(let e in t)u(t[e].object),delete t[e];delete n[e]}}delete r[e.id]}function C(e){for(let t in r){let n=r[t];for(let t in n){let r=n[t];if(r[e.id]===void 0)continue;let i=r[e.id];for(let e in i)u(i[e].object),delete i[e];delete r[e.id]}}}function w(e){for(let t in r){let n=r[t],i=e.isInstancedMesh===!0?e.id:0,a=n[i];if(a!==void 0){for(let e in a){let t=a[e];for(let e in t)u(t[e].object),delete t[e];delete a[e]}delete n[i],Object.keys(n).length===0&&delete r[t]}}}function T(){E(),o=!0,a!==i&&(a=i,l(a.object))}function E(){i.geometry=null,i.program=null,i.wireframe=!1}return{setup:s,reset:T,resetDefaultState:E,dispose:x,releaseStatesOfGeometry:S,releaseStatesOfObject:w,releaseStatesOfProgram:C,initAttributes:h,enableAttribute:g,disableUnusedAttributes:v}}function P_(e,t,n){let r;function i(e){r=e}function a(t,i){e.drawArrays(r,t,i),n.update(i,r,1)}function o(t,i,a){a!==0&&(e.drawArraysInstanced(r,t,i,a),n.update(i,r,a))}function s(e,i,a){if(a===0)return;t.get(`WEBGL_multi_draw`).multiDrawArraysWEBGL(r,e,0,i,0,a);let o=0;for(let e=0;e<a;e++)o+=i[e];n.update(o,r,1)}this.setMode=i,this.render=a,this.renderInstances=o,this.renderMultiDraw=s}function F_(e,t,n,r){let i;function a(){if(i!==void 0)return i;if(t.has(`EXT_texture_filter_anisotropic`)===!0){let n=t.get(`EXT_texture_filter_anisotropic`);i=e.getParameter(n.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else i=0;return i}function o(t){return!(t!==1023&&r.convert(t)!==e.getParameter(e.IMPLEMENTATION_COLOR_READ_FORMAT))}function s(n){let i=n===1016&&(t.has(`EXT_color_buffer_half_float`)||t.has(`EXT_color_buffer_float`));return!(n!==1009&&r.convert(n)!==e.getParameter(e.IMPLEMENTATION_COLOR_READ_TYPE)&&n!==1015&&!i)}function c(t){if(t===`highp`){if(e.getShaderPrecisionFormat(e.VERTEX_SHADER,e.HIGH_FLOAT).precision>0&&e.getShaderPrecisionFormat(e.FRAGMENT_SHADER,e.HIGH_FLOAT).precision>0)return`highp`;t=`mediump`}return t===`mediump`&&e.getShaderPrecisionFormat(e.VERTEX_SHADER,e.MEDIUM_FLOAT).precision>0&&e.getShaderPrecisionFormat(e.FRAGMENT_SHADER,e.MEDIUM_FLOAT).precision>0?`mediump`:`lowp`}let l=n.precision===void 0?`highp`:n.precision,u=c(l);u!==l&&(Y(`WebGLRenderer:`,l,`not supported, using`,u,`instead.`),l=u);let d=n.logarithmicDepthBuffer===!0,f=n.reversedDepthBuffer===!0&&t.has(`EXT_clip_control`);n.reversedDepthBuffer===!0&&f===!1&&Y(`WebGLRenderer: Unable to use reversed depth buffer due to missing EXT_clip_control extension. Fallback to default depth buffer.`);let p=e.getParameter(e.MAX_TEXTURE_IMAGE_UNITS),m=e.getParameter(e.MAX_VERTEX_TEXTURE_IMAGE_UNITS),h=e.getParameter(e.MAX_TEXTURE_SIZE),g=e.getParameter(e.MAX_CUBE_MAP_TEXTURE_SIZE),_=e.getParameter(e.MAX_VERTEX_ATTRIBS),v=e.getParameter(e.MAX_VERTEX_UNIFORM_VECTORS),y=e.getParameter(e.MAX_VARYING_VECTORS),b=e.getParameter(e.MAX_FRAGMENT_UNIFORM_VECTORS),x=e.getParameter(e.MAX_SAMPLES),S=e.getParameter(e.SAMPLES);return{isWebGL2:!0,getMaxAnisotropy:a,getMaxPrecision:c,textureFormatReadable:o,textureTypeReadable:s,precision:l,logarithmicDepthBuffer:d,reversedDepthBuffer:f,maxTextures:p,maxVertexTextures:m,maxTextureSize:h,maxCubemapSize:g,maxAttributes:_,maxVertexUniforms:v,maxVaryings:y,maxFragmentUniforms:b,maxSamples:x,samples:S}}function I_(e){let t=this,n=null,r=0,i=!1,a=!1,o=new Gh,s=new Q,c={value:null,needsUpdate:!1};this.uniform=c,this.numPlanes=0,this.numIntersection=0,this.init=function(e,t){let n=e.length!==0||t||r!==0||i;return i=t,r=e.length,n},this.beginShadows=function(){a=!0,u(null)},this.endShadows=function(){a=!1},this.setGlobalState=function(e,t){n=u(e,t,0)},this.setState=function(t,o,s){let d=t.clippingPlanes,f=t.clipIntersection,p=t.clipShadows,m=e.get(t);if(!i||d===null||d.length===0||a&&!p)a?u(null):l();else{let e=a?0:r,t=e*4,i=m.clippingState||null;c.value=i,i=u(d,o,t,s);for(let e=0;e!==t;++e)i[e]=n[e];m.clippingState=i,this.numIntersection=f?this.numPlanes:0,this.numPlanes+=e}};function l(){c.value!==n&&(c.value=n,c.needsUpdate=r>0),t.numPlanes=r,t.numIntersection=0}function u(e,n,r,i){let a=e===null?0:e.length,l=null;if(a!==0){if(l=c.value,i!==!0||l===null){let t=r+a*4,i=n.matrixWorldInverse;s.getNormalMatrix(i),(l===null||l.length<t)&&(l=new Float32Array(t));for(let t=0,n=r;t!==a;++t,n+=4)o.copy(e[t]).applyMatrix4(i,s),o.normal.toArray(l,n),l[n+3]=o.constant}c.value=l,c.needsUpdate=!0}return t.numPlanes=a,t.numIntersection=0,l}}var L_=4,R_=[.125,.215,.35,.446,.526,.582],z_=20,B_=256,V_=new r_,H_=new ym,U_=null,W_=0,G_=0,K_=!1,q_=new Z,J_=class{constructor(e){this._renderer=e,this._pingPongRenderTarget=null,this._lodMax=0,this._cubeSize=0,this._sizeLods=[],this._sigmas=[],this._lodMeshes=[],this._backgroundBox=null,this._cubemapMaterial=null,this._equirectMaterial=null,this._blurMaterial=null,this._ggxMaterial=null}fromScene(e,t=0,n=.1,r=100,i={}){let{size:a=256,position:o=q_}=i;U_=this._renderer.getRenderTarget(),W_=this._renderer.getActiveCubeFace(),G_=this._renderer.getActiveMipmapLevel(),K_=this._renderer.xr.enabled,this._renderer.xr.enabled=!1,this._setSize(a);let s=this._allocateTargets();return s.depthBuffer=!0,this._sceneToCubeUV(e,n,r,s,o),t>0&&this._blur(s,0,0,t),this._applyPMREM(s),this._cleanup(s),s}fromEquirectangular(e,t=null){return this._fromTexture(e,t)}fromCubemap(e,t=null){return this._fromTexture(e,t)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=tv(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=ev(),this._compileMaterial(this._equirectMaterial))}dispose(){this._dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose(),this._backgroundBox!==null&&(this._backgroundBox.geometry.dispose(),this._backgroundBox.material.dispose())}_setSize(e){this._lodMax=Math.floor(Math.log2(e)),this._cubeSize=2**this._lodMax}_dispose(){this._blurMaterial!==null&&this._blurMaterial.dispose(),this._ggxMaterial!==null&&this._ggxMaterial.dispose(),this._pingPongRenderTarget!==null&&this._pingPongRenderTarget.dispose();for(let e=0;e<this._lodMeshes.length;e++)this._lodMeshes[e].geometry.dispose()}_cleanup(e){this._renderer.setRenderTarget(U_,W_,G_),this._renderer.xr.enabled=K_,e.scissorTest=!1,Z_(e,0,0,e.width,e.height)}_fromTexture(e,t){e.mapping===301||e.mapping===302?this._setSize(e.image.length===0?16:e.image[0].width||e.image[0].image.width):this._setSize(e.image.width/4),U_=this._renderer.getRenderTarget(),W_=this._renderer.getActiveCubeFace(),G_=this._renderer.getActiveMipmapLevel(),K_=this._renderer.xr.enabled,this._renderer.xr.enabled=!1;let n=t||this._allocateTargets();return this._textureToCubeUV(e,n),this._applyPMREM(n),this._cleanup(n),n}_allocateTargets(){let e=3*Math.max(this._cubeSize,112),t=4*this._cubeSize,n={magFilter:Cd,minFilter:Cd,generateMipmaps:!1,type:Nd,format:Vd,colorSpace:Vf,depthBuffer:!1},r=X_(e,t,n);if(this._pingPongRenderTarget===null||this._pingPongRenderTarget.width!==e||this._pingPongRenderTarget.height!==t){this._pingPongRenderTarget!==null&&this._dispose(),this._pingPongRenderTarget=X_(e,t,n);let{_lodMax:r}=this;({lodMeshes:this._lodMeshes,sizeLods:this._sizeLods,sigmas:this._sigmas}=Y_(r)),this._blurMaterial=$_(r,e,t),this._ggxMaterial=Q_(r,e,t)}return r}_compileMaterial(e){let t=new Rh(new hh,e);this._renderer.compile(t,V_)}_sceneToCubeUV(e,t,n,r,i){let a=new n_(90,1,t,n),o=[1,-1,1,1,1,1],s=[1,1,1,-1,-1,-1],c=this._renderer,l=c.autoClear,u=c.toneMapping;c.getClearColor(H_),c.toneMapping=0,c.autoClear=!1,c.state.buffers.depth.getReversed()&&(c.setRenderTarget(r),c.clearDepth(),c.setRenderTarget(null)),this._backgroundBox===null&&(this._backgroundBox=new Rh(new pg,new Eh({name:`PMREM.Background`,side:1,depthWrite:!1,depthTest:!1})));let d=this._backgroundBox,f=d.material,p=!1,m=e.background;m?m.isColor&&(f.color.copy(m),e.background=null,p=!0):(f.color.copy(H_),p=!0);for(let t=0;t<6;t++){let n=t%3;n===0?(a.up.set(0,o[t],0),a.position.set(i.x,i.y,i.z),a.lookAt(i.x+s[t],i.y,i.z)):n===1?(a.up.set(0,0,o[t]),a.position.set(i.x,i.y,i.z),a.lookAt(i.x,i.y+s[t],i.z)):(a.up.set(0,o[t],0),a.position.set(i.x,i.y,i.z),a.lookAt(i.x,i.y,i.z+s[t]));let l=this._cubeSize;Z_(r,n*l,t>2?l:0,l,l),c.setRenderTarget(r),p&&c.render(d,a),c.render(e,a)}c.toneMapping=u,c.autoClear=l,e.background=m}_textureToCubeUV(e,t){let n=this._renderer,r=e.mapping===301||e.mapping===302;r?(this._cubemapMaterial===null&&(this._cubemapMaterial=tv()),this._cubemapMaterial.uniforms.flipEnvMap.value=e.isRenderTargetTexture===!1?-1:1):this._equirectMaterial===null&&(this._equirectMaterial=ev());let i=r?this._cubemapMaterial:this._equirectMaterial,a=this._lodMeshes[0];a.material=i;let o=i.uniforms;o.envMap.value=e;let s=this._cubeSize;Z_(t,0,0,3*s,2*s),n.setRenderTarget(t),n.render(a,V_)}_applyPMREM(e){let t=this._renderer,n=t.autoClear;t.autoClear=!1;let r=this._lodMeshes.length;for(let t=1;t<r;t++)this._applyGGXFilter(e,t-1,t);t.autoClear=n}_applyGGXFilter(e,t,n){let r=this._renderer,i=this._pingPongRenderTarget,a=this._ggxMaterial,o=this._lodMeshes[n];o.material=a;let s=a.uniforms,c=n/(this._lodMeshes.length-1),l=t/(this._lodMeshes.length-1),u=Math.sqrt(c*c-l*l)*(0+c*1.25),{_lodMax:d}=this,f=this._sizeLods[n],p=3*f*(n>d-L_?n-d+L_:0),m=4*(this._cubeSize-f);s.envMap.value=e.texture,s.roughness.value=u,s.mipInt.value=d-t,Z_(i,p,m,3*f,2*f),r.setRenderTarget(i),r.render(o,V_),s.envMap.value=i.texture,s.roughness.value=0,s.mipInt.value=d-n,Z_(e,p,m,3*f,2*f),r.setRenderTarget(e),r.render(o,V_)}_blur(e,t,n,r,i){let a=this._pingPongRenderTarget;this._halfBlur(e,a,t,n,r,`latitudinal`,i),this._halfBlur(a,e,n,n,r,`longitudinal`,i)}_halfBlur(e,t,n,r,i,a,o){let s=this._renderer,c=this._blurMaterial;a!==`latitudinal`&&a!==`longitudinal`&&X(`blur direction must be either latitudinal or longitudinal!`);let l=this._lodMeshes[r];l.material=c;let u=c.uniforms,d=this._sizeLods[n]-1,f=isFinite(i)?Math.PI/(2*d):2*Math.PI/(2*z_-1),p=i/f,m=isFinite(i)?1+Math.floor(3*p):z_;m>z_&&Y(`sigmaRadians, ${i}, is too large and will clip, as it requested ${m} samples when the maximum is set to ${z_}`);let h=[],g=0;for(let e=0;e<z_;++e){let t=e/p,n=Math.exp(-t*t/2);h.push(n),e===0?g+=n:e<m&&(g+=2*n)}for(let e=0;e<h.length;e++)h[e]=h[e]/g;u.envMap.value=e.texture,u.samples.value=m,u.weights.value=h,u.latitudinal.value=a===`latitudinal`,o&&(u.poleAxis.value=o);let{_lodMax:_}=this;u.dTheta.value=f,u.mipInt.value=_-n;let v=this._sizeLods[r];Z_(t,3*v*(r>_-L_?r-_+L_:0),4*(this._cubeSize-v),3*v,2*v),s.setRenderTarget(t),s.render(l,V_)}};function Y_(e){let t=[],n=[],r=[],i=e,a=e-L_+1+R_.length;for(let o=0;o<a;o++){let a=2**i;t.push(a);let s=1/a;o>e-L_?s=R_[o-e+L_-1]:o===0&&(s=0),n.push(s);let c=1/(a-2),l=-c,u=1+c,d=[l,l,u,l,u,u,l,l,u,u,l,u],f=new Float32Array(108),p=new Float32Array(72),m=new Float32Array(36);for(let e=0;e<6;e++){let t=e%3*2/3-1,n=e>2?0:-1,r=[t,n,0,t+2/3,n,0,t+2/3,n+1,0,t,n,0,t+2/3,n+1,0,t,n+1,0];f.set(r,18*e),p.set(d,12*e);let i=[e,e,e,e,e,e];m.set(i,6*e)}let h=new hh;h.setAttribute(`position`,new eh(f,3)),h.setAttribute(`uv`,new eh(p,2)),h.setAttribute(`faceIndex`,new eh(m,1)),r.push(new Rh(h,null)),i>L_&&i--}return{lodMeshes:r,sizeLods:t,sigmas:n}}function X_(e,t,n){let r=new Fp(e,t,n);return r.texture.mapping=306,r.texture.name=`PMREM.cubeUv`,r.scissorTest=!0,r}function Z_(e,t,n,r,i){e.viewport.set(t,n,r,i),e.scissor.set(t,n,r,i)}function Q_(e,t,n){return new Cg({name:`PMREMGGXConvolution`,defines:{GGX_SAMPLES:B_,CUBEUV_TEXEL_WIDTH:1/t,CUBEUV_TEXEL_HEIGHT:1/n,CUBEUV_MAX_MIP:`${e}.0`},uniforms:{envMap:{value:null},roughness:{value:0},mipInt:{value:0}},vertexShader:nv(),fragmentShader:`

			precision highp float;
			precision highp int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;
			uniform float roughness;
			uniform float mipInt;

			#define ENVMAP_TYPE_CUBE_UV
			#include <cube_uv_reflection_fragment>

			#define PI 3.14159265359

			// Van der Corput radical inverse
			float radicalInverse_VdC(uint bits) {
				bits = (bits << 16u) | (bits >> 16u);
				bits = ((bits & 0x55555555u) << 1u) | ((bits & 0xAAAAAAAAu) >> 1u);
				bits = ((bits & 0x33333333u) << 2u) | ((bits & 0xCCCCCCCCu) >> 2u);
				bits = ((bits & 0x0F0F0F0Fu) << 4u) | ((bits & 0xF0F0F0F0u) >> 4u);
				bits = ((bits & 0x00FF00FFu) << 8u) | ((bits & 0xFF00FF00u) >> 8u);
				return float(bits) * 2.3283064365386963e-10; // / 0x100000000
			}

			// Hammersley sequence
			vec2 hammersley(uint i, uint N) {
				return vec2(float(i) / float(N), radicalInverse_VdC(i));
			}

			// GGX VNDF importance sampling (Eric Heitz 2018)
			// "Sampling the GGX Distribution of Visible Normals"
			// https://jcgt.org/published/0007/04/01/
			vec3 importanceSampleGGX_VNDF(vec2 Xi, vec3 V, float roughness) {
				float alpha = roughness * roughness;

				// Section 4.1: Orthonormal basis
				vec3 T1 = vec3(1.0, 0.0, 0.0);
				vec3 T2 = cross(V, T1);

				// Section 4.2: Parameterization of projected area
				float r = sqrt(Xi.x);
				float phi = 2.0 * PI * Xi.y;
				float t1 = r * cos(phi);
				float t2 = r * sin(phi);
				float s = 0.5 * (1.0 + V.z);
				t2 = (1.0 - s) * sqrt(1.0 - t1 * t1) + s * t2;

				// Section 4.3: Reprojection onto hemisphere
				vec3 Nh = t1 * T1 + t2 * T2 + sqrt(max(0.0, 1.0 - t1 * t1 - t2 * t2)) * V;

				// Section 3.4: Transform back to ellipsoid configuration
				return normalize(vec3(alpha * Nh.x, alpha * Nh.y, max(0.0, Nh.z)));
			}

			void main() {
				vec3 N = normalize(vOutputDirection);
				vec3 V = N; // Assume view direction equals normal for pre-filtering

				vec3 prefilteredColor = vec3(0.0);
				float totalWeight = 0.0;

				// For very low roughness, just sample the environment directly
				if (roughness < 0.001) {
					gl_FragColor = vec4(bilinearCubeUV(envMap, N, mipInt), 1.0);
					return;
				}

				// Tangent space basis for VNDF sampling
				vec3 up = abs(N.z) < 0.999 ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);
				vec3 tangent = normalize(cross(up, N));
				vec3 bitangent = cross(N, tangent);

				for(uint i = 0u; i < uint(GGX_SAMPLES); i++) {
					vec2 Xi = hammersley(i, uint(GGX_SAMPLES));

					// For PMREM, V = N, so in tangent space V is always (0, 0, 1)
					vec3 H_tangent = importanceSampleGGX_VNDF(Xi, vec3(0.0, 0.0, 1.0), roughness);

					// Transform H back to world space
					vec3 H = normalize(tangent * H_tangent.x + bitangent * H_tangent.y + N * H_tangent.z);
					vec3 L = normalize(2.0 * dot(V, H) * H - V);

					float NdotL = max(dot(N, L), 0.0);

					if(NdotL > 0.0) {
						// Sample environment at fixed mip level
						// VNDF importance sampling handles the distribution filtering
						vec3 sampleColor = bilinearCubeUV(envMap, L, mipInt);

						// Weight by NdotL for the split-sum approximation
						// VNDF PDF naturally accounts for the visible microfacet distribution
						prefilteredColor += sampleColor * NdotL;
						totalWeight += NdotL;
					}
				}

				if (totalWeight > 0.0) {
					prefilteredColor = prefilteredColor / totalWeight;
				}

				gl_FragColor = vec4(prefilteredColor, 1.0);
			}
		`,blending:0,depthTest:!1,depthWrite:!1})}function $_(e,t,n){let r=new Float32Array(z_),i=new Z(0,1,0);return new Cg({name:`SphericalGaussianBlur`,defines:{n:z_,CUBEUV_TEXEL_WIDTH:1/t,CUBEUV_TEXEL_HEIGHT:1/n,CUBEUV_MAX_MIP:`${e}.0`},uniforms:{envMap:{value:null},samples:{value:1},weights:{value:r},latitudinal:{value:!1},dTheta:{value:0},mipInt:{value:0},poleAxis:{value:i}},vertexShader:nv(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;
			uniform int samples;
			uniform float weights[ n ];
			uniform bool latitudinal;
			uniform float dTheta;
			uniform float mipInt;
			uniform vec3 poleAxis;

			#define ENVMAP_TYPE_CUBE_UV
			#include <cube_uv_reflection_fragment>

			vec3 getSample( float theta, vec3 axis ) {

				float cosTheta = cos( theta );
				// Rodrigues' axis-angle rotation
				vec3 sampleDirection = vOutputDirection * cosTheta
					+ cross( axis, vOutputDirection ) * sin( theta )
					+ axis * dot( axis, vOutputDirection ) * ( 1.0 - cosTheta );

				return bilinearCubeUV( envMap, sampleDirection, mipInt );

			}

			void main() {

				vec3 axis = latitudinal ? poleAxis : cross( poleAxis, vOutputDirection );

				if ( all( equal( axis, vec3( 0.0 ) ) ) ) {

					axis = vec3( vOutputDirection.z, 0.0, - vOutputDirection.x );

				}

				axis = normalize( axis );

				gl_FragColor = vec4( 0.0, 0.0, 0.0, 1.0 );
				gl_FragColor.rgb += weights[ 0 ] * getSample( 0.0, axis );

				for ( int i = 1; i < n; i++ ) {

					if ( i >= samples ) {

						break;

					}

					float theta = dTheta * float( i );
					gl_FragColor.rgb += weights[ i ] * getSample( -1.0 * theta, axis );
					gl_FragColor.rgb += weights[ i ] * getSample( theta, axis );

				}

			}
		`,blending:0,depthTest:!1,depthWrite:!1})}function ev(){return new Cg({name:`EquirectangularToCubeUV`,uniforms:{envMap:{value:null}},vertexShader:nv(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			varying vec3 vOutputDirection;

			uniform sampler2D envMap;

			#include <common>

			void main() {

				vec3 outputDirection = normalize( vOutputDirection );
				vec2 uv = equirectUv( outputDirection );

				gl_FragColor = vec4( texture2D ( envMap, uv ).rgb, 1.0 );

			}
		`,blending:0,depthTest:!1,depthWrite:!1})}function tv(){return new Cg({name:`CubemapToCubeUV`,uniforms:{envMap:{value:null},flipEnvMap:{value:-1}},vertexShader:nv(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			uniform float flipEnvMap;

			varying vec3 vOutputDirection;

			uniform samplerCube envMap;

			void main() {

				gl_FragColor = textureCube( envMap, vec3( flipEnvMap * vOutputDirection.x, vOutputDirection.yz ) );

			}
		`,blending:0,depthTest:!1,depthWrite:!1})}function nv(){return`

		precision mediump float;
		precision mediump int;

		attribute float faceIndex;

		varying vec3 vOutputDirection;

		// RH coordinate system; PMREM face-indexing convention
		vec3 getDirection( vec2 uv, float face ) {

			uv = 2.0 * uv - 1.0;

			vec3 direction = vec3( uv, 1.0 );

			if ( face == 0.0 ) {

				direction = direction.zyx; // ( 1, v, u ) pos x

			} else if ( face == 1.0 ) {

				direction = direction.xzy;
				direction.xz *= -1.0; // ( -u, 1, -v ) pos y

			} else if ( face == 2.0 ) {

				direction.x *= -1.0; // ( -u, v, 1 ) pos z

			} else if ( face == 3.0 ) {

				direction = direction.zyx;
				direction.xz *= -1.0; // ( -1, v, -u ) neg x

			} else if ( face == 4.0 ) {

				direction = direction.xzy;
				direction.xy *= -1.0; // ( -u, -1, v ) neg y

			} else if ( face == 5.0 ) {

				direction.z *= -1.0; // ( u, v, -1 ) neg z

			}

			return direction;

		}

		void main() {

			vOutputDirection = getDirection( uv, faceIndex );
			gl_Position = vec4( position, 1.0 );

		}
	`}var rv=class extends Fp{constructor(e=1,t={}){super(e,e,t),this.isWebGLCubeRenderTarget=!0;let n={width:e,height:e,depth:1},r=[n,n,n,n,n,n];this.texture=new lg(r),this._setTextureOptions(t),this.texture.isRenderTargetTexture=!0}fromEquirectangularTexture(e,t){this.texture.type=t.type,this.texture.colorSpace=t.colorSpace,this.texture.generateMipmaps=t.generateMipmaps,this.texture.minFilter=t.minFilter,this.texture.magFilter=t.magFilter;let n={uniforms:{tEquirect:{value:null}},vertexShader:`

				varying vec3 vWorldDirection;

				vec3 transformDirection( in vec3 dir, in mat4 matrix ) {

					return normalize( ( matrix * vec4( dir, 0.0 ) ).xyz );

				}

				void main() {

					vWorldDirection = transformDirection( position, modelMatrix );

					#include <begin_vertex>
					#include <project_vertex>

				}
			`,fragmentShader:`

				uniform sampler2D tEquirect;

				varying vec3 vWorldDirection;

				#include <common>

				void main() {

					vec3 direction = normalize( vWorldDirection );

					vec2 sampleUV = equirectUv( direction );

					gl_FragColor = texture2D( tEquirect, sampleUV );

				}
			`},r=new pg(5,5,5),i=new Cg({name:`CubemapFromEquirect`,uniforms:hg(n.uniforms),vertexShader:n.vertexShader,fragmentShader:n.fragmentShader,side:1,blending:0});i.uniforms.tEquirect.value=t;let a=new Rh(r,i),o=t.minFilter;return t.minFilter===1008&&(t.minFilter=Cd),new l_(1,10,this).update(e,a),t.minFilter=o,a.geometry.dispose(),a.material.dispose(),this}clear(e,t=!0,n=!0,r=!0){let i=e.getRenderTarget();for(let i=0;i<6;i++)e.setRenderTarget(this,i),e.clear(t,n,r);e.setRenderTarget(i)}};function iv(e){let t=new WeakMap,n=new WeakMap,r=null;function i(e,t=!1){return e==null?null:t?o(e):a(e)}function a(n){if(n&&n.isTexture){let r=n.mapping;if(r===303||r===304)if(t.has(n)){let e=t.get(n).texture;return s(e,n.mapping)}else{let r=n.image;if(r&&r.height>0){let i=new rv(r.height);return i.fromEquirectangularTexture(e,n),t.set(n,i),n.addEventListener(`dispose`,l),s(i.texture,n.mapping)}else return null}}return n}function o(t){if(t&&t.isTexture){let i=t.mapping,a=i===303||i===304,o=i===301||i===302;if(a||o){let i=n.get(t),s=i===void 0?0:i.texture.pmremVersion;if(t.isRenderTargetTexture&&t.pmremVersion!==s)return r===null&&(r=new J_(e)),i=a?r.fromEquirectangular(t,i):r.fromCubemap(t,i),i.texture.pmremVersion=t.pmremVersion,n.set(t,i),i.texture;if(i!==void 0)return i.texture;{let s=t.image;return a&&s&&s.height>0||o&&s&&c(s)?(r===null&&(r=new J_(e)),i=a?r.fromEquirectangular(t):r.fromCubemap(t),i.texture.pmremVersion=t.pmremVersion,n.set(t,i),t.addEventListener(`dispose`,u),i.texture):null}}}return t}function s(e,t){return t===303?e.mapping=301:t===304&&(e.mapping=302),e}function c(e){let t=0;for(let n=0;n<6;n++)e[n]!==void 0&&t++;return t===6}function l(e){let n=e.target;n.removeEventListener(`dispose`,l);let r=t.get(n);r!==void 0&&(t.delete(n),r.dispose())}function u(e){let t=e.target;t.removeEventListener(`dispose`,u);let r=n.get(t);r!==void 0&&(n.delete(t),r.dispose())}function d(){t=new WeakMap,n=new WeakMap,r!==null&&(r.dispose(),r=null)}return{get:i,dispose:d}}function av(e){let t={};function n(n){if(t[n]!==void 0)return t[n];let r=e.getExtension(n);return t[n]=r,r}return{has:function(e){return n(e)!==null},init:function(){n(`EXT_color_buffer_float`),n(`WEBGL_clip_cull_distance`),n(`OES_texture_float_linear`),n(`EXT_color_buffer_half_float`),n(`WEBGL_multisampled_render_to_texture`),n(`WEBGL_render_shared_exponent`)},get:function(e){let t=n(e);return t===null&&tp(`WebGLRenderer: `+e+` extension not supported.`),t}}}function ov(e,t,n,r){let i={},a=new WeakMap;function o(e){let s=e.target;s.index!==null&&t.remove(s.index);for(let e in s.attributes)t.remove(s.attributes[e]);s.removeEventListener(`dispose`,o),delete i[s.id];let c=a.get(s);c&&(t.remove(c),a.delete(s)),r.releaseStatesOfGeometry(s),s.isInstancedBufferGeometry===!0&&delete s._maxInstanceCount,n.memory.geometries--}function s(e,t){return i[t.id]===!0?t:(t.addEventListener(`dispose`,o),i[t.id]=!0,n.memory.geometries++,t)}function c(n){let r=n.attributes;for(let n in r)t.update(r[n],e.ARRAY_BUFFER)}function l(e){let n=[],r=e.index,i=e.attributes.position,o=0;if(i===void 0)return;if(r!==null){let e=r.array;o=r.version;for(let t=0,r=e.length;t<r;t+=3){let r=e[t+0],i=e[t+1],a=e[t+2];n.push(r,i,i,a,a,r)}}else{let e=i.array;o=i.version;for(let t=0,r=e.length/3-1;t<r;t+=3){let e=t+0,r=t+1,i=t+2;n.push(e,r,r,i,i,e)}}let s=new(i.count>=65535?nh:th)(n,1);s.version=o;let c=a.get(e);c&&t.remove(c),a.set(e,s)}function u(e){let t=a.get(e);if(t){let n=e.index;n!==null&&t.version<n.version&&l(e)}else l(e);return a.get(e)}return{get:s,update:c,getWireframeAttribute:u}}function sv(e,t,n){let r;function i(e){r=e}let a,o;function s(e){a=e.type,o=e.bytesPerElement}function c(t,i){e.drawElements(r,i,a,t*o),n.update(i,r,1)}function l(t,i,s){s!==0&&(e.drawElementsInstanced(r,i,a,t*o,s),n.update(i,r,s))}function u(e,i,o){if(o===0)return;t.get(`WEBGL_multi_draw`).multiDrawElementsWEBGL(r,i,0,a,e,0,o);let s=0;for(let e=0;e<o;e++)s+=i[e];n.update(s,r,1)}this.setMode=i,this.setIndex=s,this.render=c,this.renderInstances=l,this.renderMultiDraw=u}function cv(e){let t={geometries:0,textures:0},n={frame:0,calls:0,triangles:0,points:0,lines:0};function r(t,r,i){switch(n.calls++,r){case e.TRIANGLES:n.triangles+=t/3*i;break;case e.LINES:n.lines+=t/2*i;break;case e.LINE_STRIP:n.lines+=i*(t-1);break;case e.LINE_LOOP:n.lines+=i*t;break;case e.POINTS:n.points+=i*t;break;default:X(`WebGLInfo: Unknown draw mode:`,r);break}}function i(){n.calls=0,n.triangles=0,n.points=0,n.lines=0}return{memory:t,render:n,programs:null,autoReset:!0,reset:i,update:r}}function lv(e,t,n){let r=new WeakMap,i=new Np;function a(a,o,s){let c=a.morphTargetInfluences,l=o.morphAttributes.position||o.morphAttributes.normal||o.morphAttributes.color,u=l===void 0?0:l.length,d=r.get(o);if(d===void 0||d.count!==u){d!==void 0&&d.texture.dispose();let e=o.morphAttributes.position!==void 0,n=o.morphAttributes.normal!==void 0,a=o.morphAttributes.color!==void 0,s=o.morphAttributes.position||[],c=o.morphAttributes.normal||[],l=o.morphAttributes.color||[],p=0;e===!0&&(p=1),n===!0&&(p=2),a===!0&&(p=3);let m=o.attributes.position.count*p,h=1;m>t.maxTextureSize&&(h=Math.ceil(m/t.maxTextureSize),m=t.maxTextureSize);let g=new Float32Array(m*h*4*u),_=new Ip(g,m,h,u);_.type=Md,_.needsUpdate=!0;let v=p*4;for(let t=0;t<u;t++){let r=s[t],o=c[t],u=l[t],d=m*h*4*t;for(let t=0;t<r.count;t++){let s=t*v;e===!0&&(i.fromBufferAttribute(r,t),g[d+s+0]=i.x,g[d+s+1]=i.y,g[d+s+2]=i.z,g[d+s+3]=0),n===!0&&(i.fromBufferAttribute(o,t),g[d+s+4]=i.x,g[d+s+5]=i.y,g[d+s+6]=i.z,g[d+s+7]=0),a===!0&&(i.fromBufferAttribute(u,t),g[d+s+8]=i.x,g[d+s+9]=i.y,g[d+s+10]=i.z,g[d+s+11]=u.itemSize===4?i.w:1)}}d={count:u,texture:_,size:new mp(m,h)},r.set(o,d);function f(){_.dispose(),r.delete(o),o.removeEventListener(`dispose`,f)}o.addEventListener(`dispose`,f)}if(a.isInstancedMesh===!0&&a.morphTexture!==null)s.getUniforms().setValue(e,`morphTexture`,a.morphTexture,n);else{let t=0;for(let e=0;e<c.length;e++)t+=c[e];let n=o.morphTargetsRelative?1:1-t;s.getUniforms().setValue(e,`morphTargetBaseInfluence`,n),s.getUniforms().setValue(e,`morphTargetInfluences`,c)}s.getUniforms().setValue(e,`morphTargetsTexture`,d.texture,n),s.getUniforms().setValue(e,`morphTargetsTextureSize`,d.size)}return{update:a}}function uv(e,t,n,r,i){let a=new WeakMap;function o(r){let o=i.render.frame,s=r.geometry,l=t.get(r,s);if(a.get(l)!==o&&(t.update(l),a.set(l,o)),r.isInstancedMesh&&(r.hasEventListener(`dispose`,c)===!1&&r.addEventListener(`dispose`,c),a.get(r)!==o&&(n.update(r.instanceMatrix,e.ARRAY_BUFFER),r.instanceColor!==null&&n.update(r.instanceColor,e.ARRAY_BUFFER),a.set(r,o))),r.isSkinnedMesh){let e=r.skeleton;a.get(e)!==o&&(e.update(),a.set(e,o))}return l}function s(){a=new WeakMap}function c(e){let t=e.target;t.removeEventListener(`dispose`,c),r.releaseStatesOfObject(t),n.remove(t.instanceMatrix),t.instanceColor!==null&&n.remove(t.instanceColor)}return{update:o,dispose:s}}var dv={1:`LINEAR_TONE_MAPPING`,2:`REINHARD_TONE_MAPPING`,3:`CINEON_TONE_MAPPING`,4:`ACES_FILMIC_TONE_MAPPING`,6:`AGX_TONE_MAPPING`,7:`NEUTRAL_TONE_MAPPING`,5:`CUSTOM_TONE_MAPPING`};function fv(e,t,n,r,i,a){let o=new Fp(t,n,{type:e,depthBuffer:i,stencilBuffer:a,samples:r?4:0,depthTexture:i?new ug(t,n):void 0}),s=new Fp(t,n,{type:Nd,depthBuffer:!1,stencilBuffer:!1}),c=new hh;c.setAttribute(`position`,new rh([-1,3,0,-1,-1,0,3,-1,0],3)),c.setAttribute(`uv`,new rh([0,2,0,0,2,0],2));let l=new wg({uniforms:{tDiffuse:{value:null}},vertexShader:`
			precision highp float;

			uniform mat4 modelViewMatrix;
			uniform mat4 projectionMatrix;

			attribute vec3 position;
			attribute vec2 uv;

			varying vec2 vUv;

			void main() {
				vUv = uv;
				gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
			}`,fragmentShader:`
			precision highp float;

			uniform sampler2D tDiffuse;

			varying vec2 vUv;

			#include <tonemapping_pars_fragment>
			#include <colorspace_pars_fragment>

			void main() {
				gl_FragColor = texture2D( tDiffuse, vUv );

				#ifdef LINEAR_TONE_MAPPING
					gl_FragColor.rgb = LinearToneMapping( gl_FragColor.rgb );
				#elif defined( REINHARD_TONE_MAPPING )
					gl_FragColor.rgb = ReinhardToneMapping( gl_FragColor.rgb );
				#elif defined( CINEON_TONE_MAPPING )
					gl_FragColor.rgb = CineonToneMapping( gl_FragColor.rgb );
				#elif defined( ACES_FILMIC_TONE_MAPPING )
					gl_FragColor.rgb = ACESFilmicToneMapping( gl_FragColor.rgb );
				#elif defined( AGX_TONE_MAPPING )
					gl_FragColor.rgb = AgXToneMapping( gl_FragColor.rgb );
				#elif defined( NEUTRAL_TONE_MAPPING )
					gl_FragColor.rgb = NeutralToneMapping( gl_FragColor.rgb );
				#elif defined( CUSTOM_TONE_MAPPING )
					gl_FragColor.rgb = CustomToneMapping( gl_FragColor.rgb );
				#endif

				#ifdef SRGB_TRANSFER
					gl_FragColor = sRGBTransferOETF( gl_FragColor );
				#endif
			}`,depthTest:!1,depthWrite:!1}),u=new Rh(c,l),d=new r_(-1,1,1,-1,0,1),f=null,p=null,m=!1,h,g=null,_=[],v=!1;this.setSize=function(e,t){o.setSize(e,t),s.setSize(e,t);for(let n=0;n<_.length;n++){let r=_[n];r.setSize&&r.setSize(e,t)}},this.setEffects=function(e){_=e,v=_.length>0&&_[0].isRenderPass===!0;let t=o.width,n=o.height;for(let e=0;e<_.length;e++){let r=_[e];r.setSize&&r.setSize(t,n)}},this.begin=function(e,t){if(m||e.toneMapping===0&&_.length===0)return!1;if(g=t,t!==null){let e=t.width,n=t.height;(o.width!==e||o.height!==n)&&this.setSize(e,n)}return v===!1&&e.setRenderTarget(o),h=e.toneMapping,e.toneMapping=0,!0},this.hasRenderPass=function(){return v},this.end=function(e,t){e.toneMapping=h,m=!0;let n=o,r=s;for(let i=0;i<_.length;i++){let a=_[i];if(a.enabled!==!1&&(a.render(e,r,n,t),a.needsSwap!==!1)){let e=n;n=r,r=e}}if(f!==e.outputColorSpace||p!==e.toneMapping){f=e.outputColorSpace,p=e.toneMapping,l.defines={},Sp.getTransfer(f)===`srgb`&&(l.defines.SRGB_TRANSFER=``);let t=dv[p];t&&(l.defines[t]=``),l.needsUpdate=!0}l.uniforms.tDiffuse.value=n.texture,e.setRenderTarget(g),e.render(u,d),g=null,m=!1},this.isCompositing=function(){return m},this.dispose=function(){o.depthTexture&&o.depthTexture.dispose(),o.dispose(),s.dispose(),c.dispose(),l.dispose()}}var pv=new Mp,mv=new ug(1,1),hv=new Ip,gv=new Lp,_v=new lg,vv=[],yv=[],bv=new Float32Array(16),xv=new Float32Array(9),Sv=new Float32Array(4);function Cv(e,t,n){let r=e[0];if(r<=0||r>0)return e;let i=t*n,a=vv[i];if(a===void 0&&(a=new Float32Array(i),vv[i]=a),t!==0){r.toArray(a,0);for(let r=1,i=0;r!==t;++r)i+=n,e[r].toArray(a,i)}return a}function wv(e,t){if(e.length!==t.length)return!1;for(let n=0,r=e.length;n<r;n++)if(e[n]!==t[n])return!1;return!0}function Tv(e,t){for(let n=0,r=t.length;n<r;n++)e[n]=t[n]}function Ev(e,t){let n=yv[t];n===void 0&&(n=new Int32Array(t),yv[t]=n);for(let r=0;r!==t;++r)n[r]=e.allocateTextureUnit();return n}function Dv(e,t){let n=this.cache;n[0]!==t&&(e.uniform1f(this.addr,t),n[0]=t)}function Ov(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2f(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(wv(n,t))return;e.uniform2fv(this.addr,t),Tv(n,t)}}function kv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3f(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else if(t.r!==void 0)(n[0]!==t.r||n[1]!==t.g||n[2]!==t.b)&&(e.uniform3f(this.addr,t.r,t.g,t.b),n[0]=t.r,n[1]=t.g,n[2]=t.b);else{if(wv(n,t))return;e.uniform3fv(this.addr,t),Tv(n,t)}}function Av(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4f(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(wv(n,t))return;e.uniform4fv(this.addr,t),Tv(n,t)}}function jv(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(wv(n,t))return;e.uniformMatrix2fv(this.addr,!1,t),Tv(n,t)}else{if(wv(n,r))return;Sv.set(r),e.uniformMatrix2fv(this.addr,!1,Sv),Tv(n,r)}}function Mv(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(wv(n,t))return;e.uniformMatrix3fv(this.addr,!1,t),Tv(n,t)}else{if(wv(n,r))return;xv.set(r),e.uniformMatrix3fv(this.addr,!1,xv),Tv(n,r)}}function Nv(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(wv(n,t))return;e.uniformMatrix4fv(this.addr,!1,t),Tv(n,t)}else{if(wv(n,r))return;bv.set(r),e.uniformMatrix4fv(this.addr,!1,bv),Tv(n,r)}}function Pv(e,t){let n=this.cache;n[0]!==t&&(e.uniform1i(this.addr,t),n[0]=t)}function Fv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2i(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(wv(n,t))return;e.uniform2iv(this.addr,t),Tv(n,t)}}function Iv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3i(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else{if(wv(n,t))return;e.uniform3iv(this.addr,t),Tv(n,t)}}function Lv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4i(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(wv(n,t))return;e.uniform4iv(this.addr,t),Tv(n,t)}}function Rv(e,t){let n=this.cache;n[0]!==t&&(e.uniform1ui(this.addr,t),n[0]=t)}function zv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2ui(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(wv(n,t))return;e.uniform2uiv(this.addr,t),Tv(n,t)}}function Bv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3ui(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else{if(wv(n,t))return;e.uniform3uiv(this.addr,t),Tv(n,t)}}function Vv(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4ui(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(wv(n,t))return;e.uniform4uiv(this.addr,t),Tv(n,t)}}function Hv(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i);let a;this.type===e.SAMPLER_2D_SHADOW?(mv.compareFunction=n.isReversedDepthBuffer()?518:515,a=mv):a=pv,n.setTexture2D(t||a,i)}function Uv(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTexture3D(t||gv,i)}function Wv(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTextureCube(t||_v,i)}function Gv(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTexture2DArray(t||hv,i)}function Kv(e){switch(e){case 5126:return Dv;case 35664:return Ov;case 35665:return kv;case 35666:return Av;case 35674:return jv;case 35675:return Mv;case 35676:return Nv;case 5124:case 35670:return Pv;case 35667:case 35671:return Fv;case 35668:case 35672:return Iv;case 35669:case 35673:return Lv;case 5125:return Rv;case 36294:return zv;case 36295:return Bv;case 36296:return Vv;case 35678:case 36198:case 36298:case 36306:case 35682:return Hv;case 35679:case 36299:case 36307:return Uv;case 35680:case 36300:case 36308:case 36293:return Wv;case 36289:case 36303:case 36311:case 36292:return Gv}}function qv(e,t){e.uniform1fv(this.addr,t)}function Jv(e,t){let n=Cv(t,this.size,2);e.uniform2fv(this.addr,n)}function Yv(e,t){let n=Cv(t,this.size,3);e.uniform3fv(this.addr,n)}function Xv(e,t){let n=Cv(t,this.size,4);e.uniform4fv(this.addr,n)}function Zv(e,t){let n=Cv(t,this.size,4);e.uniformMatrix2fv(this.addr,!1,n)}function Qv(e,t){let n=Cv(t,this.size,9);e.uniformMatrix3fv(this.addr,!1,n)}function $v(e,t){let n=Cv(t,this.size,16);e.uniformMatrix4fv(this.addr,!1,n)}function ey(e,t){e.uniform1iv(this.addr,t)}function ty(e,t){e.uniform2iv(this.addr,t)}function ny(e,t){e.uniform3iv(this.addr,t)}function ry(e,t){e.uniform4iv(this.addr,t)}function iy(e,t){e.uniform1uiv(this.addr,t)}function ay(e,t){e.uniform2uiv(this.addr,t)}function oy(e,t){e.uniform3uiv(this.addr,t)}function sy(e,t){e.uniform4uiv(this.addr,t)}function cy(e,t,n){let r=this.cache,i=t.length,a=Ev(n,i);wv(r,a)||(e.uniform1iv(this.addr,a),Tv(r,a));let o;o=this.type===e.SAMPLER_2D_SHADOW?mv:pv;for(let e=0;e!==i;++e)n.setTexture2D(t[e]||o,a[e])}function ly(e,t,n){let r=this.cache,i=t.length,a=Ev(n,i);wv(r,a)||(e.uniform1iv(this.addr,a),Tv(r,a));for(let e=0;e!==i;++e)n.setTexture3D(t[e]||gv,a[e])}function uy(e,t,n){let r=this.cache,i=t.length,a=Ev(n,i);wv(r,a)||(e.uniform1iv(this.addr,a),Tv(r,a));for(let e=0;e!==i;++e)n.setTextureCube(t[e]||_v,a[e])}function dy(e,t,n){let r=this.cache,i=t.length,a=Ev(n,i);wv(r,a)||(e.uniform1iv(this.addr,a),Tv(r,a));for(let e=0;e!==i;++e)n.setTexture2DArray(t[e]||hv,a[e])}function fy(e){switch(e){case 5126:return qv;case 35664:return Jv;case 35665:return Yv;case 35666:return Xv;case 35674:return Zv;case 35675:return Qv;case 35676:return $v;case 5124:case 35670:return ey;case 35667:case 35671:return ty;case 35668:case 35672:return ny;case 35669:case 35673:return ry;case 5125:return iy;case 36294:return ay;case 36295:return oy;case 36296:return sy;case 35678:case 36198:case 36298:case 36306:case 35682:return cy;case 35679:case 36299:case 36307:return ly;case 35680:case 36300:case 36308:case 36293:return uy;case 36289:case 36303:case 36311:case 36292:return dy}}var py=class{constructor(e,t,n){this.id=e,this.addr=n,this.cache=[],this.type=t.type,this.setValue=Kv(t.type)}},my=class{constructor(e,t,n){this.id=e,this.addr=n,this.cache=[],this.type=t.type,this.size=t.size,this.setValue=fy(t.type)}},hy=class{constructor(e){this.id=e,this.seq=[],this.map={}}setValue(e,t,n){let r=this.seq;for(let i=0,a=r.length;i!==a;++i){let a=r[i];a.setValue(e,t[a.id],n)}}},gy=/(\w+)(\])?(\[|\.)?/g;function _y(e,t){e.seq.push(t),e.map[t.id]=t}function vy(e,t,n){let r=e.name,i=r.length;for(gy.lastIndex=0;;){let a=gy.exec(r),o=gy.lastIndex,s=a[1],c=a[2]===`]`,l=a[3];if(c&&(s|=0),l===void 0||l===`[`&&o+2===i){_y(n,l===void 0?new py(s,e,t):new my(s,e,t));break}else{let e=n.map[s];e===void 0&&(e=new hy(s),_y(n,e)),n=e}}}var yy=class{constructor(e,t){this.seq=[],this.map={};let n=e.getProgramParameter(t,e.ACTIVE_UNIFORMS);for(let r=0;r<n;++r){let n=e.getActiveUniform(t,r);vy(n,e.getUniformLocation(t,n.name),this)}let r=[],i=[];for(let t of this.seq)t.type===e.SAMPLER_2D_SHADOW||t.type===e.SAMPLER_CUBE_SHADOW||t.type===e.SAMPLER_2D_ARRAY_SHADOW?r.push(t):i.push(t);r.length>0&&(this.seq=r.concat(i))}setValue(e,t,n,r){let i=this.map[t];i!==void 0&&i.setValue(e,n,r)}setOptional(e,t,n){let r=t[n];r!==void 0&&this.setValue(e,n,r)}static upload(e,t,n,r){for(let i=0,a=t.length;i!==a;++i){let a=t[i],o=n[a.id];o.needsUpdate!==!1&&a.setValue(e,o.value,r)}}static seqWithValue(e,t){let n=[];for(let r=0,i=e.length;r!==i;++r){let i=e[r];i.id in t&&n.push(i)}return n}};function by(e,t,n){let r=e.createShader(t);return e.shaderSource(r,n),e.compileShader(r),r}var xy=37297,Sy=0;function Cy(e,t){let n=e.split(`
`),r=[],i=Math.max(t-6,0),a=Math.min(t+6,n.length);for(let e=i;e<a;e++){let i=e+1;r.push(`${i===t?`>`:` `} ${i}: ${n[e]}`)}return r.join(`
`)}var wy=new Q;function Ty(e){Sp._getMatrix(wy,Sp.workingColorSpace,e);let t=`mat3( ${wy.elements.map(e=>e.toFixed(4))} )`;switch(Sp.getTransfer(e)){case Hf:return[t,`LinearTransferOETF`];case Uf:return[t,`sRGBTransferOETF`];default:return Y(`WebGLProgram: Unsupported color space: `,e),[t,`LinearTransferOETF`]}}function Ey(e,t,n){let r=e.getShaderParameter(t,e.COMPILE_STATUS),i=(e.getShaderInfoLog(t)||``).trim();if(r&&i===``)return``;let a=/ERROR: 0:(\d+)/.exec(i);if(a){let r=parseInt(a[1]);return n.toUpperCase()+`

`+i+`

`+Cy(e.getShaderSource(t),r)}else return i}function Dy(e,t){let n=Ty(t);return[`vec4 ${e}( vec4 value ) {`,`	return ${n[1]}( vec4( value.rgb * ${n[0]}, value.a ) );`,`}`].join(`
`)}var Oy={1:`Linear`,2:`Reinhard`,3:`Cineon`,4:`ACESFilmic`,6:`AgX`,7:`Neutral`,5:`Custom`};function ky(e,t){let n=Oy[t];return n===void 0?(Y(`WebGLProgram: Unsupported toneMapping:`,t),`vec3 `+e+`( vec3 color ) { return LinearToneMapping( color ); }`):`vec3 `+e+`( vec3 color ) { return `+n+`ToneMapping( color ); }`}var Ay=new Z;function jy(){return Sp.getLuminanceCoefficients(Ay),[`float luminance( const in vec3 rgb ) {`,`	const vec3 weights = vec3( ${Ay.x.toFixed(4)}, ${Ay.y.toFixed(4)}, ${Ay.z.toFixed(4)} );`,`	return dot( weights, rgb );`,`}`].join(`
`)}function My(e){return[e.extensionClipCullDistance?`#extension GL_ANGLE_clip_cull_distance : require`:``,e.extensionMultiDraw?`#extension GL_ANGLE_multi_draw : require`:``].filter(Fy).join(`
`)}function Ny(e){let t=[];for(let n in e){let r=e[n];r!==!1&&t.push(`#define `+n+` `+r)}return t.join(`
`)}function Py(e,t){let n={},r=e.getProgramParameter(t,e.ACTIVE_ATTRIBUTES);for(let i=0;i<r;i++){let r=e.getActiveAttrib(t,i),a=r.name,o=1;r.type===e.FLOAT_MAT2&&(o=2),r.type===e.FLOAT_MAT3&&(o=3),r.type===e.FLOAT_MAT4&&(o=4),n[a]={type:r.type,location:e.getAttribLocation(t,a),locationSize:o}}return n}function Fy(e){return e!==``}function Iy(e,t){let n=t.numSpotLightShadows+t.numSpotLightMaps-t.numSpotLightShadowsWithMaps;return e.replace(/NUM_DIR_LIGHTS/g,t.numDirLights).replace(/NUM_SPOT_LIGHTS/g,t.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,t.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,n).replace(/NUM_RECT_AREA_LIGHTS/g,t.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,t.numPointLights).replace(/NUM_HEMI_LIGHTS/g,t.numHemiLights).replace(/NUM_DIR_LIGHT_SHADOWS/g,t.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,t.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,t.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,t.numPointLightShadows)}function Ly(e,t){return e.replace(/NUM_CLIPPING_PLANES/g,t.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,t.numClippingPlanes-t.numClipIntersection)}var Ry=/^[ \t]*#include +<([\w\d./]+)>/gm;function zy(e){return e.replace(Ry,Vy)}var By=new Map;function Vy(e,t){let n=D_[t];if(n===void 0){let e=By.get(t);if(e!==void 0)n=D_[e],Y(`WebGLRenderer: Shader chunk "%s" has been deprecated. Use "%s" instead.`,t,e);else throw Error(`THREE.WebGLProgram: Can not resolve #include <`+t+`>`)}return zy(n)}var Hy=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function Uy(e){return e.replace(Hy,Wy)}function Wy(e,t,n,r){let i=``;for(let e=parseInt(t);e<parseInt(n);e++)i+=r.replace(/\[\s*i\s*\]/g,`[ `+e+` ]`).replace(/UNROLLED_LOOP_INDEX/g,e);return i}function Gy(e){let t=`precision ${e.precision} float;
	precision ${e.precision} int;
	precision ${e.precision} sampler2D;
	precision ${e.precision} samplerCube;
	precision ${e.precision} sampler3D;
	precision ${e.precision} sampler2DArray;
	precision ${e.precision} sampler2DShadow;
	precision ${e.precision} samplerCubeShadow;
	precision ${e.precision} sampler2DArrayShadow;
	precision ${e.precision} isampler2D;
	precision ${e.precision} isampler3D;
	precision ${e.precision} isamplerCube;
	precision ${e.precision} isampler2DArray;
	precision ${e.precision} usampler2D;
	precision ${e.precision} usampler3D;
	precision ${e.precision} usamplerCube;
	precision ${e.precision} usampler2DArray;
	`;return e.precision===`highp`?t+=`
#define HIGH_PRECISION`:e.precision===`mediump`?t+=`
#define MEDIUM_PRECISION`:e.precision===`lowp`&&(t+=`
#define LOW_PRECISION`),t}var Ky={1:`SHADOWMAP_TYPE_PCF`,3:`SHADOWMAP_TYPE_VSM`};function qy(e){return Ky[e.shadowMapType]||`SHADOWMAP_TYPE_BASIC`}var Jy={301:`ENVMAP_TYPE_CUBE`,302:`ENVMAP_TYPE_CUBE`,306:`ENVMAP_TYPE_CUBE_UV`};function Yy(e){return e.envMap===!1?`ENVMAP_TYPE_CUBE`:Jy[e.envMapMode]||`ENVMAP_TYPE_CUBE`}var Xy={302:`ENVMAP_MODE_REFRACTION`};function Zy(e){return e.envMap===!1?`ENVMAP_MODE_REFLECTION`:Xy[e.envMapMode]||`ENVMAP_MODE_REFLECTION`}var Qy={0:`ENVMAP_BLENDING_MULTIPLY`,1:`ENVMAP_BLENDING_MIX`,2:`ENVMAP_BLENDING_ADD`};function $y(e){return e.envMap===!1?`ENVMAP_BLENDING_NONE`:Qy[e.combine]||`ENVMAP_BLENDING_NONE`}function eb(e){let t=e.envMapCubeUVHeight;if(t===null)return null;let n=Math.log2(t)-2,r=1/t;return{texelWidth:1/(3*Math.max(2**n,112)),texelHeight:r,maxMip:n}}function tb(e,t,n,r){let i=e.getContext(),a=n.defines,o=n.vertexShader,s=n.fragmentShader,c=qy(n),l=Yy(n),u=Zy(n),d=$y(n),f=eb(n),p=My(n),m=Ny(a),h=i.createProgram(),g,_,v=n.glslVersion?`#version `+n.glslVersion+`
`:``;n.isRawShaderMaterial?(g=[`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m].filter(Fy).join(`
`),g.length>0&&(g+=`
`),_=[`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m].filter(Fy).join(`
`),_.length>0&&(_+=`
`)):(g=[Gy(n),`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m,n.extensionClipCullDistance?`#define USE_CLIP_DISTANCE`:``,n.batching?`#define USE_BATCHING`:``,n.batchingColor?`#define USE_BATCHING_COLOR`:``,n.instancing?`#define USE_INSTANCING`:``,n.instancingColor?`#define USE_INSTANCING_COLOR`:``,n.instancingMorph?`#define USE_INSTANCING_MORPH`:``,n.useFog&&n.fog?`#define USE_FOG`:``,n.useFog&&n.fogExp2?`#define FOG_EXP2`:``,n.map?`#define USE_MAP`:``,n.envMap?`#define USE_ENVMAP`:``,n.envMap?`#define `+u:``,n.lightMap?`#define USE_LIGHTMAP`:``,n.aoMap?`#define USE_AOMAP`:``,n.bumpMap?`#define USE_BUMPMAP`:``,n.normalMap?`#define USE_NORMALMAP`:``,n.normalMapObjectSpace?`#define USE_NORMALMAP_OBJECTSPACE`:``,n.normalMapTangentSpace?`#define USE_NORMALMAP_TANGENTSPACE`:``,n.displacementMap?`#define USE_DISPLACEMENTMAP`:``,n.emissiveMap?`#define USE_EMISSIVEMAP`:``,n.anisotropy?`#define USE_ANISOTROPY`:``,n.anisotropyMap?`#define USE_ANISOTROPYMAP`:``,n.clearcoatMap?`#define USE_CLEARCOATMAP`:``,n.clearcoatRoughnessMap?`#define USE_CLEARCOAT_ROUGHNESSMAP`:``,n.clearcoatNormalMap?`#define USE_CLEARCOAT_NORMALMAP`:``,n.iridescenceMap?`#define USE_IRIDESCENCEMAP`:``,n.iridescenceThicknessMap?`#define USE_IRIDESCENCE_THICKNESSMAP`:``,n.specularMap?`#define USE_SPECULARMAP`:``,n.specularColorMap?`#define USE_SPECULAR_COLORMAP`:``,n.specularIntensityMap?`#define USE_SPECULAR_INTENSITYMAP`:``,n.roughnessMap?`#define USE_ROUGHNESSMAP`:``,n.metalnessMap?`#define USE_METALNESSMAP`:``,n.alphaMap?`#define USE_ALPHAMAP`:``,n.alphaHash?`#define USE_ALPHAHASH`:``,n.transmission?`#define USE_TRANSMISSION`:``,n.transmissionMap?`#define USE_TRANSMISSIONMAP`:``,n.thicknessMap?`#define USE_THICKNESSMAP`:``,n.sheenColorMap?`#define USE_SHEEN_COLORMAP`:``,n.sheenRoughnessMap?`#define USE_SHEEN_ROUGHNESSMAP`:``,n.mapUv?`#define MAP_UV `+n.mapUv:``,n.alphaMapUv?`#define ALPHAMAP_UV `+n.alphaMapUv:``,n.lightMapUv?`#define LIGHTMAP_UV `+n.lightMapUv:``,n.aoMapUv?`#define AOMAP_UV `+n.aoMapUv:``,n.emissiveMapUv?`#define EMISSIVEMAP_UV `+n.emissiveMapUv:``,n.bumpMapUv?`#define BUMPMAP_UV `+n.bumpMapUv:``,n.normalMapUv?`#define NORMALMAP_UV `+n.normalMapUv:``,n.displacementMapUv?`#define DISPLACEMENTMAP_UV `+n.displacementMapUv:``,n.metalnessMapUv?`#define METALNESSMAP_UV `+n.metalnessMapUv:``,n.roughnessMapUv?`#define ROUGHNESSMAP_UV `+n.roughnessMapUv:``,n.anisotropyMapUv?`#define ANISOTROPYMAP_UV `+n.anisotropyMapUv:``,n.clearcoatMapUv?`#define CLEARCOATMAP_UV `+n.clearcoatMapUv:``,n.clearcoatNormalMapUv?`#define CLEARCOAT_NORMALMAP_UV `+n.clearcoatNormalMapUv:``,n.clearcoatRoughnessMapUv?`#define CLEARCOAT_ROUGHNESSMAP_UV `+n.clearcoatRoughnessMapUv:``,n.iridescenceMapUv?`#define IRIDESCENCEMAP_UV `+n.iridescenceMapUv:``,n.iridescenceThicknessMapUv?`#define IRIDESCENCE_THICKNESSMAP_UV `+n.iridescenceThicknessMapUv:``,n.sheenColorMapUv?`#define SHEEN_COLORMAP_UV `+n.sheenColorMapUv:``,n.sheenRoughnessMapUv?`#define SHEEN_ROUGHNESSMAP_UV `+n.sheenRoughnessMapUv:``,n.specularMapUv?`#define SPECULARMAP_UV `+n.specularMapUv:``,n.specularColorMapUv?`#define SPECULAR_COLORMAP_UV `+n.specularColorMapUv:``,n.specularIntensityMapUv?`#define SPECULAR_INTENSITYMAP_UV `+n.specularIntensityMapUv:``,n.transmissionMapUv?`#define TRANSMISSIONMAP_UV `+n.transmissionMapUv:``,n.thicknessMapUv?`#define THICKNESSMAP_UV `+n.thicknessMapUv:``,n.vertexTangents&&n.flatShading===!1?`#define USE_TANGENT`:``,n.vertexNormals?`#define HAS_NORMAL`:``,n.vertexColors?`#define USE_COLOR`:``,n.vertexAlphas?`#define USE_COLOR_ALPHA`:``,n.vertexUv1s?`#define USE_UV1`:``,n.vertexUv2s?`#define USE_UV2`:``,n.vertexUv3s?`#define USE_UV3`:``,n.pointsUvs?`#define USE_POINTS_UV`:``,n.flatShading?`#define FLAT_SHADED`:``,n.skinning?`#define USE_SKINNING`:``,n.morphTargets?`#define USE_MORPHTARGETS`:``,n.morphNormals&&n.flatShading===!1?`#define USE_MORPHNORMALS`:``,n.morphColors?`#define USE_MORPHCOLORS`:``,n.morphTargetsCount>0?`#define MORPHTARGETS_TEXTURE_STRIDE `+n.morphTextureStride:``,n.morphTargetsCount>0?`#define MORPHTARGETS_COUNT `+n.morphTargetsCount:``,n.doubleSided?`#define DOUBLE_SIDED`:``,n.flipSided?`#define FLIP_SIDED`:``,n.shadowMapEnabled?`#define USE_SHADOWMAP`:``,n.shadowMapEnabled?`#define `+c:``,n.sizeAttenuation?`#define USE_SIZEATTENUATION`:``,n.numLightProbes>0?`#define USE_LIGHT_PROBES`:``,n.logarithmicDepthBuffer?`#define USE_LOGARITHMIC_DEPTH_BUFFER`:``,n.reversedDepthBuffer?`#define USE_REVERSED_DEPTH_BUFFER`:``,`uniform mat4 modelMatrix;`,`uniform mat4 modelViewMatrix;`,`uniform mat4 projectionMatrix;`,`uniform mat4 viewMatrix;`,`uniform mat3 normalMatrix;`,`uniform vec3 cameraPosition;`,`uniform bool isOrthographic;`,`#ifdef USE_INSTANCING`,`	attribute mat4 instanceMatrix;`,`#endif`,`#ifdef USE_INSTANCING_COLOR`,`	attribute vec3 instanceColor;`,`#endif`,`#ifdef USE_INSTANCING_MORPH`,`	uniform sampler2D morphTexture;`,`#endif`,`attribute vec3 position;`,`attribute vec3 normal;`,`attribute vec2 uv;`,`#ifdef USE_UV1`,`	attribute vec2 uv1;`,`#endif`,`#ifdef USE_UV2`,`	attribute vec2 uv2;`,`#endif`,`#ifdef USE_UV3`,`	attribute vec2 uv3;`,`#endif`,`#ifdef USE_TANGENT`,`	attribute vec4 tangent;`,`#endif`,`#if defined( USE_COLOR_ALPHA )`,`	attribute vec4 color;`,`#elif defined( USE_COLOR )`,`	attribute vec3 color;`,`#endif`,`#ifdef USE_SKINNING`,`	attribute vec4 skinIndex;`,`	attribute vec4 skinWeight;`,`#endif`,`
`].filter(Fy).join(`
`),_=[Gy(n),`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m,n.useFog&&n.fog?`#define USE_FOG`:``,n.useFog&&n.fogExp2?`#define FOG_EXP2`:``,n.alphaToCoverage?`#define ALPHA_TO_COVERAGE`:``,n.map?`#define USE_MAP`:``,n.matcap?`#define USE_MATCAP`:``,n.envMap?`#define USE_ENVMAP`:``,n.envMap?`#define `+l:``,n.envMap?`#define `+u:``,n.envMap?`#define `+d:``,f?`#define CUBEUV_TEXEL_WIDTH `+f.texelWidth:``,f?`#define CUBEUV_TEXEL_HEIGHT `+f.texelHeight:``,f?`#define CUBEUV_MAX_MIP `+f.maxMip+`.0`:``,n.lightMap?`#define USE_LIGHTMAP`:``,n.aoMap?`#define USE_AOMAP`:``,n.bumpMap?`#define USE_BUMPMAP`:``,n.normalMap?`#define USE_NORMALMAP`:``,n.normalMapObjectSpace?`#define USE_NORMALMAP_OBJECTSPACE`:``,n.normalMapTangentSpace?`#define USE_NORMALMAP_TANGENTSPACE`:``,n.packedNormalMap?`#define USE_PACKED_NORMALMAP`:``,n.emissiveMap?`#define USE_EMISSIVEMAP`:``,n.anisotropy?`#define USE_ANISOTROPY`:``,n.anisotropyMap?`#define USE_ANISOTROPYMAP`:``,n.clearcoat?`#define USE_CLEARCOAT`:``,n.clearcoatMap?`#define USE_CLEARCOATMAP`:``,n.clearcoatRoughnessMap?`#define USE_CLEARCOAT_ROUGHNESSMAP`:``,n.clearcoatNormalMap?`#define USE_CLEARCOAT_NORMALMAP`:``,n.dispersion?`#define USE_DISPERSION`:``,n.iridescence?`#define USE_IRIDESCENCE`:``,n.iridescenceMap?`#define USE_IRIDESCENCEMAP`:``,n.iridescenceThicknessMap?`#define USE_IRIDESCENCE_THICKNESSMAP`:``,n.specularMap?`#define USE_SPECULARMAP`:``,n.specularColorMap?`#define USE_SPECULAR_COLORMAP`:``,n.specularIntensityMap?`#define USE_SPECULAR_INTENSITYMAP`:``,n.roughnessMap?`#define USE_ROUGHNESSMAP`:``,n.metalnessMap?`#define USE_METALNESSMAP`:``,n.alphaMap?`#define USE_ALPHAMAP`:``,n.alphaTest?`#define USE_ALPHATEST`:``,n.alphaHash?`#define USE_ALPHAHASH`:``,n.sheen?`#define USE_SHEEN`:``,n.sheenColorMap?`#define USE_SHEEN_COLORMAP`:``,n.sheenRoughnessMap?`#define USE_SHEEN_ROUGHNESSMAP`:``,n.transmission?`#define USE_TRANSMISSION`:``,n.transmissionMap?`#define USE_TRANSMISSIONMAP`:``,n.thicknessMap?`#define USE_THICKNESSMAP`:``,n.vertexTangents&&n.flatShading===!1?`#define USE_TANGENT`:``,n.vertexColors||n.instancingColor?`#define USE_COLOR`:``,n.vertexAlphas||n.batchingColor?`#define USE_COLOR_ALPHA`:``,n.vertexUv1s?`#define USE_UV1`:``,n.vertexUv2s?`#define USE_UV2`:``,n.vertexUv3s?`#define USE_UV3`:``,n.pointsUvs?`#define USE_POINTS_UV`:``,n.gradientMap?`#define USE_GRADIENTMAP`:``,n.flatShading?`#define FLAT_SHADED`:``,n.doubleSided?`#define DOUBLE_SIDED`:``,n.flipSided?`#define FLIP_SIDED`:``,n.shadowMapEnabled?`#define USE_SHADOWMAP`:``,n.shadowMapEnabled?`#define `+c:``,n.premultipliedAlpha?`#define PREMULTIPLIED_ALPHA`:``,n.numLightProbes>0?`#define USE_LIGHT_PROBES`:``,n.numLightProbeGrids>0?`#define USE_LIGHT_PROBES_GRID`:``,n.decodeVideoTexture?`#define DECODE_VIDEO_TEXTURE`:``,n.decodeVideoTextureEmissive?`#define DECODE_VIDEO_TEXTURE_EMISSIVE`:``,n.logarithmicDepthBuffer?`#define USE_LOGARITHMIC_DEPTH_BUFFER`:``,n.reversedDepthBuffer?`#define USE_REVERSED_DEPTH_BUFFER`:``,`uniform mat4 viewMatrix;`,`uniform vec3 cameraPosition;`,`uniform bool isOrthographic;`,n.toneMapping===0?``:`#define TONE_MAPPING`,n.toneMapping===0?``:D_.tonemapping_pars_fragment,n.toneMapping===0?``:ky(`toneMapping`,n.toneMapping),n.dithering?`#define DITHERING`:``,n.opaque?`#define OPAQUE`:``,D_.colorspace_pars_fragment,Dy(`linearToOutputTexel`,n.outputColorSpace),jy(),n.useDepthPacking?`#define DEPTH_PACKING `+n.depthPacking:``,`
`].filter(Fy).join(`
`)),o=zy(o),o=Iy(o,n),o=Ly(o,n),s=zy(s),s=Iy(s,n),s=Ly(s,n),o=Uy(o),s=Uy(s),n.isRawShaderMaterial!==!0&&(v=`#version 300 es
`,g=[p,`#define attribute in`,`#define varying out`,`#define texture2D texture`].join(`
`)+`
`+g,_=[`#define varying in`,n.glslVersion===`300 es`?``:`layout(location = 0) out highp vec4 pc_fragColor;`,n.glslVersion===`300 es`?``:`#define gl_FragColor pc_fragColor`,`#define gl_FragDepthEXT gl_FragDepth`,`#define texture2D texture`,`#define textureCube texture`,`#define texture2DProj textureProj`,`#define texture2DLodEXT textureLod`,`#define texture2DProjLodEXT textureProjLod`,`#define textureCubeLodEXT textureLod`,`#define texture2DGradEXT textureGrad`,`#define texture2DProjGradEXT textureProjGrad`,`#define textureCubeGradEXT textureGrad`].join(`
`)+`
`+_);let y=v+g+o,b=v+_+s,x=by(i,i.VERTEX_SHADER,y),S=by(i,i.FRAGMENT_SHADER,b);i.attachShader(h,x),i.attachShader(h,S),n.index0AttributeName===void 0?n.hasPositionAttribute===!0&&i.bindAttribLocation(h,0,`position`):i.bindAttribLocation(h,0,n.index0AttributeName),i.linkProgram(h);function C(t){if(e.debug.checkShaderErrors){let n=i.getProgramInfoLog(h)||``,r=i.getShaderInfoLog(x)||``,a=i.getShaderInfoLog(S)||``,o=n.trim(),s=r.trim(),c=a.trim(),l=!0,u=!0;if(i.getProgramParameter(h,i.LINK_STATUS)===!1)if(l=!1,typeof e.debug.onShaderError==`function`)e.debug.onShaderError(i,h,x,S);else{let e=Ey(i,x,`vertex`),n=Ey(i,S,`fragment`);X(`WebGLProgram: Shader Error `+i.getError()+` - VALIDATE_STATUS `+i.getProgramParameter(h,i.VALIDATE_STATUS)+`

Material Name: `+t.name+`
Material Type: `+t.type+`

Program Info Log: `+o+`
`+e+`
`+n)}else o===``?(s===``||c===``)&&(u=!1):Y(`WebGLProgram: Program Info Log:`,o);u&&(t.diagnostics={runnable:l,programLog:o,vertexShader:{log:s,prefix:g},fragmentShader:{log:c,prefix:_}})}i.deleteShader(x),i.deleteShader(S),w=new yy(i,h),T=Py(i,h)}let w;this.getUniforms=function(){return w===void 0&&C(this),w};let T;this.getAttributes=function(){return T===void 0&&C(this),T};let E=n.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return E===!1&&(E=i.getProgramParameter(h,xy)),E},this.destroy=function(){r.releaseStatesOfProgram(this),i.deleteProgram(h),this.program=void 0},this.type=n.shaderType,this.name=n.shaderName,this.id=Sy++,this.cacheKey=t,this.usedTimes=1,this.program=h,this.vertexShader=x,this.fragmentShader=S,this}var nb=0,rb=class{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(e,t,n){let r=this._getShaderCacheForMaterial(e);return r.has(t)===!1&&(r.add(t),t.usedTimes++),r.has(n)===!1&&(r.add(n),n.usedTimes++),this}remove(e){let t=this.materialCache.get(e);for(let e of t)e.usedTimes--,e.usedTimes===0&&this.shaderCache.delete(e.code);return this.materialCache.delete(e),this}getVertexShaderStage(e){return this._getShaderStage(e.vertexShader)}getFragmentShaderStage(e){return this._getShaderStage(e.fragmentShader)}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(e){let t=this.materialCache,n=t.get(e);return n===void 0&&(n=new Set,t.set(e,n)),n}_getShaderStage(e){let t=this.shaderCache,n=t.get(e);return n===void 0&&(n=new ib(e),t.set(e,n)),n}},ib=class{constructor(e){this.id=nb++,this.code=e,this.usedTimes=0}};function ab(e){return e===1030||e===37490||e===36285}function ob(e,t,n,r,i,a){let o=new Yp,s=new rb,c=new Set,l=[],u=new Map,d=r.logarithmicDepthBuffer,f=r.precision,p={MeshDepthMaterial:`depth`,MeshDistanceMaterial:`distance`,MeshNormalMaterial:`normal`,MeshBasicMaterial:`basic`,MeshLambertMaterial:`lambert`,MeshPhongMaterial:`phong`,MeshToonMaterial:`toon`,MeshStandardMaterial:`physical`,MeshPhysicalMaterial:`physical`,MeshMatcapMaterial:`matcap`,LineBasicMaterial:`basic`,LineDashedMaterial:`dashed`,PointsMaterial:`points`,ShadowMaterial:`shadow`,SpriteMaterial:`sprite`};function m(e){return c.add(e),e===0?`uv`:`uv${e}`}function h(i,o,l,u,h,g){let _=u.fog,v=h.geometry,y=i.isMeshStandardMaterial||i.isMeshLambertMaterial||i.isMeshPhongMaterial?u.environment:null,b=i.isMeshStandardMaterial||i.isMeshLambertMaterial&&!i.envMap||i.isMeshPhongMaterial&&!i.envMap,x=t.get(i.envMap||y,b),S=x&&x.mapping===306?x.image.height:null,C=p[i.type];i.precision!==null&&(f=r.getMaxPrecision(i.precision),f!==i.precision&&Y(`WebGLProgram.getParameters:`,i.precision,`not supported, using`,f,`instead.`));let w=v.morphAttributes.position||v.morphAttributes.normal||v.morphAttributes.color,T=w===void 0?0:w.length,E=0;v.morphAttributes.position!==void 0&&(E=1),v.morphAttributes.normal!==void 0&&(E=2),v.morphAttributes.color!==void 0&&(E=3);let D,O,k,A;if(C){let e=O_[C];D=e.vertexShader,O=e.fragmentShader}else{D=i.vertexShader,O=i.fragmentShader;let e=s.getVertexShaderStage(i),t=s.getFragmentShaderStage(i);s.update(i,e,t),k=e.id,A=t.id}let j=e.getRenderTarget(),M=e.state.buffers.depth.getReversed(),N=h.isInstancedMesh===!0,P=h.isBatchedMesh===!0,ee=!!i.map,te=!!i.matcap,ne=!!x,re=!!i.aoMap,ie=!!i.lightMap,ae=!!i.bumpMap&&i.wireframe===!1,F=!!i.normalMap,oe=!!i.displacementMap,se=!!i.emissiveMap,ce=!!i.metalnessMap,le=!!i.roughnessMap,ue=i.anisotropy>0,de=i.clearcoat>0,fe=i.dispersion>0,pe=i.iridescence>0,I=i.sheen>0,me=i.transmission>0,he=ue&&!!i.anisotropyMap,ge=de&&!!i.clearcoatMap,_e=de&&!!i.clearcoatNormalMap,ve=de&&!!i.clearcoatRoughnessMap,ye=pe&&!!i.iridescenceMap,be=pe&&!!i.iridescenceThicknessMap,L=I&&!!i.sheenColorMap,xe=I&&!!i.sheenRoughnessMap,Se=!!i.specularMap,Ce=!!i.specularColorMap,R=!!i.specularIntensityMap,we=me&&!!i.transmissionMap,z=me&&!!i.thicknessMap,Te=!!i.gradientMap,Ee=!!i.alphaMap,De=i.alphaTest>0,B=!!i.alphaHash,Oe=!!i.extensions,ke=0;i.toneMapped&&(j===null||j.isXRRenderTarget===!0)&&(ke=e.toneMapping);let Ae={shaderID:C,shaderType:i.type,shaderName:i.name,vertexShader:D,fragmentShader:O,defines:i.defines,customVertexShaderID:k,customFragmentShaderID:A,isRawShaderMaterial:i.isRawShaderMaterial===!0,glslVersion:i.glslVersion,precision:f,batching:P,batchingColor:P&&h._colorsTexture!==null,instancing:N,instancingColor:N&&h.instanceColor!==null,instancingMorph:N&&h.morphTexture!==null,outputColorSpace:j===null?e.outputColorSpace:j.isXRRenderTarget===!0?j.texture.colorSpace:Sp.workingColorSpace,alphaToCoverage:!!i.alphaToCoverage,map:ee,matcap:te,envMap:ne,envMapMode:ne&&x.mapping,envMapCubeUVHeight:S,aoMap:re,lightMap:ie,bumpMap:ae,normalMap:F,displacementMap:oe,emissiveMap:se,normalMapObjectSpace:F&&i.normalMapType===1,normalMapTangentSpace:F&&i.normalMapType===0,packedNormalMap:F&&i.normalMapType===0&&ab(i.normalMap.format),metalnessMap:ce,roughnessMap:le,anisotropy:ue,anisotropyMap:he,clearcoat:de,clearcoatMap:ge,clearcoatNormalMap:_e,clearcoatRoughnessMap:ve,dispersion:fe,iridescence:pe,iridescenceMap:ye,iridescenceThicknessMap:be,sheen:I,sheenColorMap:L,sheenRoughnessMap:xe,specularMap:Se,specularColorMap:Ce,specularIntensityMap:R,transmission:me,transmissionMap:we,thicknessMap:z,gradientMap:Te,opaque:i.transparent===!1&&i.blending===1&&i.alphaToCoverage===!1,alphaMap:Ee,alphaTest:De,alphaHash:B,combine:i.combine,mapUv:ee&&m(i.map.channel),aoMapUv:re&&m(i.aoMap.channel),lightMapUv:ie&&m(i.lightMap.channel),bumpMapUv:ae&&m(i.bumpMap.channel),normalMapUv:F&&m(i.normalMap.channel),displacementMapUv:oe&&m(i.displacementMap.channel),emissiveMapUv:se&&m(i.emissiveMap.channel),metalnessMapUv:ce&&m(i.metalnessMap.channel),roughnessMapUv:le&&m(i.roughnessMap.channel),anisotropyMapUv:he&&m(i.anisotropyMap.channel),clearcoatMapUv:ge&&m(i.clearcoatMap.channel),clearcoatNormalMapUv:_e&&m(i.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:ve&&m(i.clearcoatRoughnessMap.channel),iridescenceMapUv:ye&&m(i.iridescenceMap.channel),iridescenceThicknessMapUv:be&&m(i.iridescenceThicknessMap.channel),sheenColorMapUv:L&&m(i.sheenColorMap.channel),sheenRoughnessMapUv:xe&&m(i.sheenRoughnessMap.channel),specularMapUv:Se&&m(i.specularMap.channel),specularColorMapUv:Ce&&m(i.specularColorMap.channel),specularIntensityMapUv:R&&m(i.specularIntensityMap.channel),transmissionMapUv:we&&m(i.transmissionMap.channel),thicknessMapUv:z&&m(i.thicknessMap.channel),alphaMapUv:Ee&&m(i.alphaMap.channel),vertexTangents:!!v.attributes.tangent&&(F||ue),vertexNormals:!!v.attributes.normal,vertexColors:i.vertexColors,vertexAlphas:i.vertexColors===!0&&!!v.attributes.color&&v.attributes.color.itemSize===4,pointsUvs:h.isPoints===!0&&!!v.attributes.uv&&(ee||Ee),fog:!!_,useFog:i.fog===!0,fogExp2:!!_&&_.isFogExp2,flatShading:i.wireframe===!1&&(i.flatShading===!0||v.attributes.normal===void 0&&F===!1&&(i.isMeshLambertMaterial||i.isMeshPhongMaterial||i.isMeshStandardMaterial||i.isMeshPhysicalMaterial)),sizeAttenuation:i.sizeAttenuation===!0,logarithmicDepthBuffer:d,reversedDepthBuffer:M,skinning:h.isSkinnedMesh===!0,hasPositionAttribute:v.attributes.position!==void 0,morphTargets:v.morphAttributes.position!==void 0,morphNormals:v.morphAttributes.normal!==void 0,morphColors:v.morphAttributes.color!==void 0,morphTargetsCount:T,morphTextureStride:E,numDirLights:o.directional.length,numPointLights:o.point.length,numSpotLights:o.spot.length,numSpotLightMaps:o.spotLightMap.length,numRectAreaLights:o.rectArea.length,numHemiLights:o.hemi.length,numDirLightShadows:o.directionalShadowMap.length,numPointLightShadows:o.pointShadowMap.length,numSpotLightShadows:o.spotShadowMap.length,numSpotLightShadowsWithMaps:o.numSpotLightShadowsWithMaps,numLightProbes:o.numLightProbes,numLightProbeGrids:g.length,numClippingPlanes:a.numPlanes,numClipIntersection:a.numIntersection,dithering:i.dithering,shadowMapEnabled:e.shadowMap.enabled&&l.length>0,shadowMapType:e.shadowMap.type,toneMapping:ke,decodeVideoTexture:ee&&i.map.isVideoTexture===!0&&Sp.getTransfer(i.map.colorSpace)===`srgb`,decodeVideoTextureEmissive:se&&i.emissiveMap.isVideoTexture===!0&&Sp.getTransfer(i.emissiveMap.colorSpace)===`srgb`,premultipliedAlpha:i.premultipliedAlpha,doubleSided:i.side===2,flipSided:i.side===1,useDepthPacking:i.depthPacking>=0,depthPacking:i.depthPacking||0,index0AttributeName:i.index0AttributeName,extensionClipCullDistance:Oe&&i.extensions.clipCullDistance===!0&&n.has(`WEBGL_clip_cull_distance`),extensionMultiDraw:(Oe&&i.extensions.multiDraw===!0||P)&&n.has(`WEBGL_multi_draw`),rendererExtensionParallelShaderCompile:n.has(`KHR_parallel_shader_compile`),customProgramCacheKey:i.customProgramCacheKey()};return Ae.vertexUv1s=c.has(1),Ae.vertexUv2s=c.has(2),Ae.vertexUv3s=c.has(3),c.clear(),Ae}function g(t){let n=[];if(t.shaderID?n.push(t.shaderID):(n.push(t.customVertexShaderID),n.push(t.customFragmentShaderID)),t.defines!==void 0)for(let e in t.defines)n.push(e),n.push(t.defines[e]);return t.isRawShaderMaterial===!1&&(_(n,t),v(n,t),n.push(e.outputColorSpace)),n.push(t.customProgramCacheKey),n.join()}function _(e,t){e.push(t.precision),e.push(t.outputColorSpace),e.push(t.envMapMode),e.push(t.envMapCubeUVHeight),e.push(t.mapUv),e.push(t.alphaMapUv),e.push(t.lightMapUv),e.push(t.aoMapUv),e.push(t.bumpMapUv),e.push(t.normalMapUv),e.push(t.displacementMapUv),e.push(t.emissiveMapUv),e.push(t.metalnessMapUv),e.push(t.roughnessMapUv),e.push(t.anisotropyMapUv),e.push(t.clearcoatMapUv),e.push(t.clearcoatNormalMapUv),e.push(t.clearcoatRoughnessMapUv),e.push(t.iridescenceMapUv),e.push(t.iridescenceThicknessMapUv),e.push(t.sheenColorMapUv),e.push(t.sheenRoughnessMapUv),e.push(t.specularMapUv),e.push(t.specularColorMapUv),e.push(t.specularIntensityMapUv),e.push(t.transmissionMapUv),e.push(t.thicknessMapUv),e.push(t.combine),e.push(t.fogExp2),e.push(t.sizeAttenuation),e.push(t.morphTargetsCount),e.push(t.morphAttributeCount),e.push(t.numDirLights),e.push(t.numPointLights),e.push(t.numSpotLights),e.push(t.numSpotLightMaps),e.push(t.numHemiLights),e.push(t.numRectAreaLights),e.push(t.numDirLightShadows),e.push(t.numPointLightShadows),e.push(t.numSpotLightShadows),e.push(t.numSpotLightShadowsWithMaps),e.push(t.numLightProbes),e.push(t.shadowMapType),e.push(t.toneMapping),e.push(t.numClippingPlanes),e.push(t.numClipIntersection),e.push(t.depthPacking)}function v(e,t){o.disableAll(),t.instancing&&o.enable(0),t.instancingColor&&o.enable(1),t.instancingMorph&&o.enable(2),t.matcap&&o.enable(3),t.envMap&&o.enable(4),t.normalMapObjectSpace&&o.enable(5),t.normalMapTangentSpace&&o.enable(6),t.clearcoat&&o.enable(7),t.iridescence&&o.enable(8),t.alphaTest&&o.enable(9),t.vertexColors&&o.enable(10),t.vertexAlphas&&o.enable(11),t.vertexUv1s&&o.enable(12),t.vertexUv2s&&o.enable(13),t.vertexUv3s&&o.enable(14),t.vertexTangents&&o.enable(15),t.anisotropy&&o.enable(16),t.alphaHash&&o.enable(17),t.batching&&o.enable(18),t.dispersion&&o.enable(19),t.batchingColor&&o.enable(20),t.gradientMap&&o.enable(21),t.packedNormalMap&&o.enable(22),t.vertexNormals&&o.enable(23),e.push(o.mask),o.disableAll(),t.fog&&o.enable(0),t.useFog&&o.enable(1),t.flatShading&&o.enable(2),t.logarithmicDepthBuffer&&o.enable(3),t.reversedDepthBuffer&&o.enable(4),t.skinning&&o.enable(5),t.morphTargets&&o.enable(6),t.morphNormals&&o.enable(7),t.morphColors&&o.enable(8),t.premultipliedAlpha&&o.enable(9),t.shadowMapEnabled&&o.enable(10),t.doubleSided&&o.enable(11),t.flipSided&&o.enable(12),t.useDepthPacking&&o.enable(13),t.dithering&&o.enable(14),t.transmission&&o.enable(15),t.sheen&&o.enable(16),t.opaque&&o.enable(17),t.pointsUvs&&o.enable(18),t.decodeVideoTexture&&o.enable(19),t.decodeVideoTextureEmissive&&o.enable(20),t.alphaToCoverage&&o.enable(21),t.numLightProbeGrids>0&&o.enable(22),t.hasPositionAttribute&&o.enable(23),e.push(o.mask)}function y(e){let t=p[e.type],n;if(t){let e=O_[t];n=bg.clone(e.uniforms)}else n=e.uniforms;return n}function b(t,n){let r=u.get(n);return r===void 0?(r=new tb(e,n,t,i),l.push(r),u.set(n,r)):++r.usedTimes,r}function x(e){if(--e.usedTimes===0){let t=l.indexOf(e);l[t]=l[l.length-1],l.pop(),u.delete(e.cacheKey),e.destroy()}}function S(e){s.remove(e)}function C(){s.dispose()}return{getParameters:h,getProgramCacheKey:g,getUniforms:y,acquireProgram:b,releaseProgram:x,releaseShaderCache:S,programs:l,dispose:C}}function sb(){let e=new WeakMap;function t(t){return e.has(t)}function n(t){let n=e.get(t);return n===void 0&&(n={},e.set(t,n)),n}function r(t){e.delete(t)}function i(t,n,r){e.get(t)[n]=r}function a(){e=new WeakMap}return{has:t,get:n,remove:r,update:i,dispose:a}}function cb(e,t){return e.groupOrder===t.groupOrder?e.renderOrder===t.renderOrder?e.material.id===t.material.id?e.materialVariant===t.materialVariant?e.z===t.z?e.id-t.id:e.z-t.z:e.materialVariant-t.materialVariant:e.material.id-t.material.id:e.renderOrder-t.renderOrder:e.groupOrder-t.groupOrder}function lb(e,t){return e.groupOrder===t.groupOrder?e.renderOrder===t.renderOrder?e.z===t.z?e.id-t.id:t.z-e.z:e.renderOrder-t.renderOrder:e.groupOrder-t.groupOrder}function ub(){let e=[],t=0,n=[],r=[],i=[];function a(){t=0,n.length=0,r.length=0,i.length=0}function o(e){let t=0;return e.isInstancedMesh&&(t+=2),e.isSkinnedMesh&&(t+=1),t}function s(n,r,i,a,s,c){let l=e[t];return l===void 0?(l={id:n.id,object:n,geometry:r,material:i,materialVariant:o(n),groupOrder:a,renderOrder:n.renderOrder,z:s,group:c},e[t]=l):(l.id=n.id,l.object=n,l.geometry=r,l.material=i,l.materialVariant=o(n),l.groupOrder=a,l.renderOrder=n.renderOrder,l.z=s,l.group=c),t++,l}function c(e,t,a,o,c,l){let u=s(e,t,a,o,c,l);a.transmission>0?r.push(u):a.transparent===!0?i.push(u):n.push(u)}function l(e,t,a,o,c,l){let u=s(e,t,a,o,c,l);a.transmission>0?r.unshift(u):a.transparent===!0?i.unshift(u):n.unshift(u)}function u(e,t,a){n.length>1&&n.sort(e||cb),r.length>1&&r.sort(t||lb),i.length>1&&i.sort(t||lb),a&&(n.reverse(),r.reverse(),i.reverse())}function d(){for(let n=t,r=e.length;n<r;n++){let t=e[n];if(t.id===null)break;t.id=null,t.object=null,t.geometry=null,t.material=null,t.group=null}}return{opaque:n,transmissive:r,transparent:i,init:a,push:c,unshift:l,finish:d,sort:u}}function db(){let e=new WeakMap;function t(t,n){let r=e.get(t),i;return r===void 0?(i=new ub,e.set(t,[i])):n>=r.length?(i=new ub,r.push(i)):i=r[n],i}function n(){e=new WeakMap}return{get:t,dispose:n}}function fb(){let e={};return{get:function(t){if(e[t.id]!==void 0)return e[t.id];let n;switch(t.type){case`DirectionalLight`:n={direction:new Z,color:new ym};break;case`SpotLight`:n={position:new Z,direction:new Z,color:new ym,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case`PointLight`:n={position:new Z,color:new ym,distance:0,decay:0};break;case`HemisphereLight`:n={direction:new Z,skyColor:new ym,groundColor:new ym};break;case`RectAreaLight`:n={color:new ym,position:new Z,halfWidth:new Z,halfHeight:new Z};break}return e[t.id]=n,n}}}function pb(){let e={};return{get:function(t){if(e[t.id]!==void 0)return e[t.id];let n;switch(t.type){case`DirectionalLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new mp};break;case`SpotLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new mp};break;case`PointLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new mp,shadowCameraNear:1,shadowCameraFar:1e3};break}return e[t.id]=n,n}}}var mb=0;function hb(e,t){return(t.castShadow?2:0)-(e.castShadow?2:0)+ +!!t.map-!!e.map}function gb(e){let t=new fb,n=pb(),r={version:0,hash:{directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let e=0;e<9;e++)r.probe.push(new Z);let i=new Z,a=new Rp,o=new Rp;function s(i){let a=0,o=0,s=0;for(let e=0;e<9;e++)r.probe[e].set(0,0,0);let c=0,l=0,u=0,d=0,f=0,p=0,m=0,h=0,g=0,_=0,v=0;i.sort(hb);for(let e=0,y=i.length;e<y;e++){let y=i[e],b=y.color,x=y.intensity,S=y.distance,C=null;if(y.shadow&&y.shadow.map&&(C=y.shadow.map.texture.format===1030?y.shadow.map.texture:y.shadow.map.depthTexture||y.shadow.map.texture),y.isAmbientLight)a+=b.r*x,o+=b.g*x,s+=b.b*x;else if(y.isLightProbe){for(let e=0;e<9;e++)r.probe[e].addScaledVector(y.sh.coefficients[e],x);v++}else if(y.isDirectionalLight){let e=t.get(y);if(e.color.copy(y.color).multiplyScalar(y.intensity),y.castShadow){let e=y.shadow,t=n.get(y);t.shadowIntensity=e.intensity,t.shadowBias=e.bias,t.shadowNormalBias=e.normalBias,t.shadowRadius=e.radius,t.shadowMapSize=e.mapSize,r.directionalShadow[c]=t,r.directionalShadowMap[c]=C,r.directionalShadowMatrix[c]=y.shadow.matrix,p++}r.directional[c]=e,c++}else if(y.isSpotLight){let e=t.get(y);e.position.setFromMatrixPosition(y.matrixWorld),e.color.copy(b).multiplyScalar(x),e.distance=S,e.coneCos=Math.cos(y.angle),e.penumbraCos=Math.cos(y.angle*(1-y.penumbra)),e.decay=y.decay,r.spot[u]=e;let i=y.shadow;if(y.map&&(r.spotLightMap[g]=y.map,g++,i.updateMatrices(y),y.castShadow&&_++),r.spotLightMatrix[u]=i.matrix,y.castShadow){let e=n.get(y);e.shadowIntensity=i.intensity,e.shadowBias=i.bias,e.shadowNormalBias=i.normalBias,e.shadowRadius=i.radius,e.shadowMapSize=i.mapSize,r.spotShadow[u]=e,r.spotShadowMap[u]=C,h++}u++}else if(y.isRectAreaLight){let e=t.get(y);e.color.copy(b).multiplyScalar(x),e.halfWidth.set(y.width*.5,0,0),e.halfHeight.set(0,y.height*.5,0),r.rectArea[d]=e,d++}else if(y.isPointLight){let e=t.get(y);if(e.color.copy(y.color).multiplyScalar(y.intensity),e.distance=y.distance,e.decay=y.decay,y.castShadow){let e=y.shadow,t=n.get(y);t.shadowIntensity=e.intensity,t.shadowBias=e.bias,t.shadowNormalBias=e.normalBias,t.shadowRadius=e.radius,t.shadowMapSize=e.mapSize,t.shadowCameraNear=e.camera.near,t.shadowCameraFar=e.camera.far,r.pointShadow[l]=t,r.pointShadowMap[l]=C,r.pointShadowMatrix[l]=y.shadow.matrix,m++}r.point[l]=e,l++}else if(y.isHemisphereLight){let e=t.get(y);e.skyColor.copy(y.color).multiplyScalar(x),e.groundColor.copy(y.groundColor).multiplyScalar(x),r.hemi[f]=e,f++}}d>0&&(e.has(`OES_texture_float_linear`)===!0?(r.rectAreaLTC1=$.LTC_FLOAT_1,r.rectAreaLTC2=$.LTC_FLOAT_2):(r.rectAreaLTC1=$.LTC_HALF_1,r.rectAreaLTC2=$.LTC_HALF_2)),r.ambient[0]=a,r.ambient[1]=o,r.ambient[2]=s;let y=r.hash;(y.directionalLength!==c||y.pointLength!==l||y.spotLength!==u||y.rectAreaLength!==d||y.hemiLength!==f||y.numDirectionalShadows!==p||y.numPointShadows!==m||y.numSpotShadows!==h||y.numSpotMaps!==g||y.numLightProbes!==v)&&(r.directional.length=c,r.spot.length=u,r.rectArea.length=d,r.point.length=l,r.hemi.length=f,r.directionalShadow.length=p,r.directionalShadowMap.length=p,r.pointShadow.length=m,r.pointShadowMap.length=m,r.spotShadow.length=h,r.spotShadowMap.length=h,r.directionalShadowMatrix.length=p,r.pointShadowMatrix.length=m,r.spotLightMatrix.length=h+g-_,r.spotLightMap.length=g,r.numSpotLightShadowsWithMaps=_,r.numLightProbes=v,y.directionalLength=c,y.pointLength=l,y.spotLength=u,y.rectAreaLength=d,y.hemiLength=f,y.numDirectionalShadows=p,y.numPointShadows=m,y.numSpotShadows=h,y.numSpotMaps=g,y.numLightProbes=v,r.version=mb++)}function c(e,t){let n=0,s=0,c=0,l=0,u=0,d=t.matrixWorldInverse;for(let t=0,f=e.length;t<f;t++){let f=e[t];if(f.isDirectionalLight){let e=r.directional[n];e.direction.setFromMatrixPosition(f.matrixWorld),i.setFromMatrixPosition(f.target.matrixWorld),e.direction.sub(i),e.direction.transformDirection(d),n++}else if(f.isSpotLight){let e=r.spot[c];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),e.direction.setFromMatrixPosition(f.matrixWorld),i.setFromMatrixPosition(f.target.matrixWorld),e.direction.sub(i),e.direction.transformDirection(d),c++}else if(f.isRectAreaLight){let e=r.rectArea[l];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),o.identity(),a.copy(f.matrixWorld),a.premultiply(d),o.extractRotation(a),e.halfWidth.set(f.width*.5,0,0),e.halfHeight.set(0,f.height*.5,0),e.halfWidth.applyMatrix4(o),e.halfHeight.applyMatrix4(o),l++}else if(f.isPointLight){let e=r.point[s];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),s++}else if(f.isHemisphereLight){let e=r.hemi[u];e.direction.setFromMatrixPosition(f.matrixWorld),e.direction.transformDirection(d),u++}}}return{setup:s,setupView:c,state:r}}function _b(e){let t=new gb(e),n=[],r=[],i=[];function a(e){d.camera=e,n.length=0,r.length=0,i.length=0}function o(e){n.push(e)}function s(e){r.push(e)}function c(e){i.push(e)}function l(){t.setup(n)}function u(e){t.setupView(n,e)}let d={lightsArray:n,shadowsArray:r,lightProbeGridArray:i,camera:null,lights:t,transmissionRenderTarget:{},textureUnits:0};return{init:a,state:d,setupLights:l,setupLightsView:u,pushLight:o,pushShadow:s,pushLightProbeGrid:c}}function vb(e){let t=new WeakMap;function n(n,r=0){let i=t.get(n),a;return i===void 0?(a=new _b(e),t.set(n,[a])):r>=i.length?(a=new _b(e),i.push(a)):a=i[r],a}function r(){t=new WeakMap}return{get:n,dispose:r}}var yb=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,bb=`uniform sampler2D shadow_pass;
uniform vec2 resolution;
uniform float radius;
void main() {
	const float samples = float( VSM_SAMPLES );
	float mean = 0.0;
	float squared_mean = 0.0;
	float uvStride = samples <= 1.0 ? 0.0 : 2.0 / ( samples - 1.0 );
	float uvStart = samples <= 1.0 ? 0.0 : - 1.0;
	for ( float i = 0.0; i < samples; i ++ ) {
		float uvOffset = uvStart + i * uvStride;
		#ifdef HORIZONTAL_PASS
			vec2 distribution = texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( uvOffset, 0.0 ) * radius ) / resolution ).rg;
			mean += distribution.x;
			squared_mean += distribution.y * distribution.y + distribution.x * distribution.x;
		#else
			float depth = texture2D( shadow_pass, ( gl_FragCoord.xy + vec2( 0.0, uvOffset ) * radius ) / resolution ).r;
			mean += depth;
			squared_mean += depth * depth;
		#endif
	}
	mean = mean / samples;
	squared_mean = squared_mean / samples;
	float std_dev = sqrt( max( 0.0, squared_mean - mean * mean ) );
	gl_FragColor = vec4( mean, std_dev, 0.0, 1.0 );
}`,xb=[new Z(1,0,0),new Z(-1,0,0),new Z(0,1,0),new Z(0,-1,0),new Z(0,0,1),new Z(0,0,-1)],Sb=[new Z(0,-1,0),new Z(0,-1,0),new Z(0,0,1),new Z(0,0,-1),new Z(0,-1,0),new Z(0,-1,0)],Cb=new Rp,wb=new Z,Tb=new Z;function Eb(e,t,n){let r=new Yh,i=new mp,a=new mp,o=new Np,s=new Eg,c=new Dg,l={},u=n.maxTextureSize,d={0:1,1:0,2:2},f=new Cg({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new mp},radius:{value:4}},vertexShader:yb,fragmentShader:bb}),p=f.clone();p.defines.HORIZONTAL_PASS=1;let m=new hh;m.setAttribute(`position`,new eh(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));let h=new Rh(m,f),g=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=1;let _=this.type;this.render=function(t,n,s){if(g.enabled===!1||g.autoUpdate===!1&&g.needsUpdate===!1||t.length===0)return;this.type===2&&(Y(`WebGLShadowMap: PCFSoftShadowMap has been deprecated. Using PCFShadowMap instead.`),this.type=1);let c=e.getRenderTarget(),l=e.getActiveCubeFace(),d=e.getActiveMipmapLevel(),f=e.state;f.setBlending(0),f.buffers.depth.getReversed()===!0?f.buffers.color.setClear(0,0,0,0):f.buffers.color.setClear(1,1,1,1),f.buffers.depth.setTest(!0),f.setScissorTest(!1);let p=_!==this.type;p&&n.traverse(function(e){e.material&&(Array.isArray(e.material)?e.material.forEach(e=>e.needsUpdate=!0):e.material.needsUpdate=!0)});for(let c=0,l=t.length;c<l;c++){let l=t[c],d=l.shadow;if(d===void 0){Y(`WebGLShadowMap:`,l,`has no shadow.`);continue}if(d.autoUpdate===!1&&d.needsUpdate===!1)continue;i.copy(d.mapSize);let m=d.getFrameExtents();i.multiply(m),a.copy(d.mapSize),(i.x>u||i.y>u)&&(i.x>u&&(a.x=Math.floor(u/m.x),i.x=a.x*m.x,d.mapSize.x=a.x),i.y>u&&(a.y=Math.floor(u/m.y),i.y=a.y*m.y,d.mapSize.y=a.y));let h=e.state.buffers.depth.getReversed();if(d.camera._reversedDepth=h,d.map===null||p===!0){if(d.map!==null&&(d.map.depthTexture!==null&&(d.map.depthTexture.dispose(),d.map.depthTexture=null),d.map.dispose()),this.type===3){if(l.isPointLight){Y(`WebGLShadowMap: VSM shadow maps are not supported for PointLights. Use PCF or BasicShadowMap instead.`);continue}d.map=new Fp(i.x,i.y,{format:Kd,type:Nd,minFilter:Cd,magFilter:Cd,generateMipmaps:!1}),d.map.texture.name=l.name+`.shadowMap`,d.map.depthTexture=new ug(i.x,i.y,Md),d.map.depthTexture.name=l.name+`.shadowMapDepth`,d.map.depthTexture.format=Hd,d.map.depthTexture.compareFunction=null,d.map.depthTexture.minFilter=bd,d.map.depthTexture.magFilter=bd}else l.isPointLight?(d.map=new rv(i.x),d.map.depthTexture=new dg(i.x,jd)):(d.map=new Fp(i.x,i.y),d.map.depthTexture=new ug(i.x,i.y,jd)),d.map.depthTexture.name=l.name+`.shadowMap`,d.map.depthTexture.format=Hd,this.type===1?(d.map.depthTexture.compareFunction=h?518:515,d.map.depthTexture.minFilter=Cd,d.map.depthTexture.magFilter=Cd):(d.map.depthTexture.compareFunction=null,d.map.depthTexture.minFilter=bd,d.map.depthTexture.magFilter=bd);d.camera.updateProjectionMatrix()}let g=d.map.isWebGLCubeRenderTarget?6:1;for(let t=0;t<g;t++){if(d.map.isWebGLCubeRenderTarget)e.setRenderTarget(d.map,t),e.clear();else{t===0&&(e.setRenderTarget(d.map),e.clear());let n=d.getViewport(t);o.set(a.x*n.x,a.y*n.y,a.x*n.z,a.y*n.w),f.viewport(o)}if(l.isPointLight){let e=d.camera,n=d.matrix,r=l.distance||e.far;r!==e.far&&(e.far=r,e.updateProjectionMatrix()),wb.setFromMatrixPosition(l.matrixWorld),e.position.copy(wb),Tb.copy(e.position),Tb.add(xb[t]),e.up.copy(Sb[t]),e.lookAt(Tb),e.updateMatrixWorld(),n.makeTranslation(-wb.x,-wb.y,-wb.z),Cb.multiplyMatrices(e.projectionMatrix,e.matrixWorldInverse),d._frustum.setFromProjectionMatrix(Cb,e.coordinateSystem,e.reversedDepth)}else d.updateMatrices(l);r=d.getFrustum(),b(n,s,d.camera,l,this.type)}d.isPointLightShadow!==!0&&this.type===3&&v(d,s),d.needsUpdate=!1}_=this.type,g.needsUpdate=!1,e.setRenderTarget(c,l,d)};function v(n,r){let a=t.update(h);f.defines.VSM_SAMPLES!==n.blurSamples&&(f.defines.VSM_SAMPLES=n.blurSamples,p.defines.VSM_SAMPLES=n.blurSamples,f.needsUpdate=!0,p.needsUpdate=!0),n.mapPass===null&&(n.mapPass=new Fp(i.x,i.y,{format:Kd,type:Nd})),f.uniforms.shadow_pass.value=n.map.depthTexture,f.uniforms.resolution.value=n.mapSize,f.uniforms.radius.value=n.radius,e.setRenderTarget(n.mapPass),e.clear(),e.renderBufferDirect(r,null,a,f,h,null),p.uniforms.shadow_pass.value=n.mapPass.texture,p.uniforms.resolution.value=n.mapSize,p.uniforms.radius.value=n.radius,e.setRenderTarget(n.map),e.clear(),e.renderBufferDirect(r,null,a,p,h,null)}function y(t,n,r,i){let a=null,o=r.isPointLight===!0?t.customDistanceMaterial:t.customDepthMaterial;if(o!==void 0)a=o;else if(a=r.isPointLight===!0?c:s,e.localClippingEnabled&&n.clipShadows===!0&&Array.isArray(n.clippingPlanes)&&n.clippingPlanes.length!==0||n.displacementMap&&n.displacementScale!==0||n.alphaMap&&n.alphaTest>0||n.map&&n.alphaTest>0||n.alphaToCoverage===!0){let e=a.uuid,t=n.uuid,r=l[e];r===void 0&&(r={},l[e]=r);let i=r[t];i===void 0&&(i=a.clone(),r[t]=i,n.addEventListener(`dispose`,x)),a=i}if(a.visible=n.visible,a.wireframe=n.wireframe,i===3?a.side=n.shadowSide===null?n.side:n.shadowSide:a.side=n.shadowSide===null?d[n.side]:n.shadowSide,a.alphaMap=n.alphaMap,a.alphaTest=n.alphaToCoverage===!0?.5:n.alphaTest,a.map=n.map,a.clipShadows=n.clipShadows,a.clippingPlanes=n.clippingPlanes,a.clipIntersection=n.clipIntersection,a.displacementMap=n.displacementMap,a.displacementScale=n.displacementScale,a.displacementBias=n.displacementBias,a.wireframeLinewidth=n.wireframeLinewidth,a.linewidth=n.linewidth,r.isPointLight===!0&&a.isMeshDistanceMaterial===!0){let t=e.properties.get(a);t.light=r}return a}function b(n,i,a,o,s){if(n.visible===!1)return;if(n.layers.test(i.layers)&&(n.isMesh||n.isLine||n.isPoints)&&(n.castShadow||n.receiveShadow&&s===3)&&(!n.frustumCulled||r.intersectsObject(n))){n.modelViewMatrix.multiplyMatrices(a.matrixWorldInverse,n.matrixWorld);let r=t.update(n),c=n.material;if(Array.isArray(c)){let t=r.groups;for(let l=0,u=t.length;l<u;l++){let u=t[l],d=c[u.materialIndex];if(d&&d.visible){let t=y(n,d,o,s);n.onBeforeShadow(e,n,i,a,r,t,u),e.renderBufferDirect(a,null,r,t,n,u),n.onAfterShadow(e,n,i,a,r,t,u)}}}else if(c.visible){let t=y(n,c,o,s);n.onBeforeShadow(e,n,i,a,r,t,null),e.renderBufferDirect(a,null,r,t,n,null),n.onAfterShadow(e,n,i,a,r,t,null)}}let c=n.children;for(let e=0,t=c.length;e<t;e++)b(c[e],i,a,o,s)}function x(e){e.target.removeEventListener(`dispose`,x);for(let t in l){let n=l[t],r=e.target.uuid;r in n&&(n[r].dispose(),delete n[r])}}}function Db(e,t){function n(){let t=!1,n=new Np,r=null,i=new Np(0,0,0,0);return{setMask:function(n){r!==n&&!t&&(e.colorMask(n,n,n,n),r=n)},setLocked:function(e){t=e},setClear:function(t,r,a,o,s){s===!0&&(t*=o,r*=o,a*=o),n.set(t,r,a,o),i.equals(n)===!1&&(e.clearColor(t,r,a,o),i.copy(n))},reset:function(){t=!1,r=null,i.set(-1,0,0,0)}}}function r(){let n=!1,r=!1,i=null,a=null,o=null;return{setReversed:function(e){if(r!==e){let n=t.get(`EXT_clip_control`);e?n.clipControlEXT(n.LOWER_LEFT_EXT,n.ZERO_TO_ONE_EXT):n.clipControlEXT(n.LOWER_LEFT_EXT,n.NEGATIVE_ONE_TO_ONE_EXT),r=e;let i=o;o=null,this.setClear(i)}},getReversed:function(){return r},setTest:function(t){t?ce(e.DEPTH_TEST):le(e.DEPTH_TEST)},setMask:function(t){i!==t&&!n&&(e.depthMask(t),i=t)},setFunc:function(t){if(r&&(t=rp[t]),a!==t){switch(t){case 0:e.depthFunc(e.NEVER);break;case 1:e.depthFunc(e.ALWAYS);break;case 2:e.depthFunc(e.LESS);break;case 3:e.depthFunc(e.LEQUAL);break;case 4:e.depthFunc(e.EQUAL);break;case 5:e.depthFunc(e.GEQUAL);break;case 6:e.depthFunc(e.GREATER);break;case 7:e.depthFunc(e.NOTEQUAL);break;default:e.depthFunc(e.LEQUAL)}a=t}},setLocked:function(e){n=e},setClear:function(t){o!==t&&(o=t,r&&(t=1-t),e.clearDepth(t))},reset:function(){n=!1,i=null,a=null,o=null,r=!1}}}function i(){let t=!1,n=null,r=null,i=null,a=null,o=null,s=null,c=null,l=null;return{setTest:function(n){t||(n?ce(e.STENCIL_TEST):le(e.STENCIL_TEST))},setMask:function(r){n!==r&&!t&&(e.stencilMask(r),n=r)},setFunc:function(t,n,o){(r!==t||i!==n||a!==o)&&(e.stencilFunc(t,n,o),r=t,i=n,a=o)},setOp:function(t,n,r){(o!==t||s!==n||c!==r)&&(e.stencilOp(t,n,r),o=t,s=n,c=r)},setLocked:function(e){t=e},setClear:function(t){l!==t&&(e.clearStencil(t),l=t)},reset:function(){t=!1,n=null,r=null,i=null,a=null,o=null,s=null,c=null,l=null}}}let a=new n,o=new r,s=new i,c=new WeakMap,l=new WeakMap,u={},d={},f={},p=new WeakMap,m=[],h=null,g=!1,_=null,v=null,y=null,b=null,x=null,S=null,C=null,w=new ym(0,0,0),T=0,E=!1,D=null,O=null,k=null,A=null,j=null,M=e.getParameter(e.MAX_COMBINED_TEXTURE_IMAGE_UNITS),N=!1,P=0,ee=e.getParameter(e.VERSION);ee.indexOf(`WebGL`)===-1?ee.indexOf(`OpenGL ES`)!==-1&&(P=parseFloat(/^OpenGL ES (\d)/.exec(ee)[1]),N=P>=2):(P=parseFloat(/^WebGL (\d)/.exec(ee)[1]),N=P>=1);let te=null,ne={},re=e.getParameter(e.SCISSOR_BOX),ie=e.getParameter(e.VIEWPORT),ae=new Np().fromArray(re),F=new Np().fromArray(ie);function oe(t,n,r,i){let a=new Uint8Array(4),o=e.createTexture();e.bindTexture(t,o),e.texParameteri(t,e.TEXTURE_MIN_FILTER,e.NEAREST),e.texParameteri(t,e.TEXTURE_MAG_FILTER,e.NEAREST);for(let o=0;o<r;o++)t===e.TEXTURE_3D||t===e.TEXTURE_2D_ARRAY?e.texImage3D(n,0,e.RGBA,1,1,i,0,e.RGBA,e.UNSIGNED_BYTE,a):e.texImage2D(n+o,0,e.RGBA,1,1,0,e.RGBA,e.UNSIGNED_BYTE,a);return o}let se={};se[e.TEXTURE_2D]=oe(e.TEXTURE_2D,e.TEXTURE_2D,1),se[e.TEXTURE_CUBE_MAP]=oe(e.TEXTURE_CUBE_MAP,e.TEXTURE_CUBE_MAP_POSITIVE_X,6),se[e.TEXTURE_2D_ARRAY]=oe(e.TEXTURE_2D_ARRAY,e.TEXTURE_2D_ARRAY,1,1),se[e.TEXTURE_3D]=oe(e.TEXTURE_3D,e.TEXTURE_3D,1,1),a.setClear(0,0,0,1),o.setClear(1),s.setClear(0),ce(e.DEPTH_TEST),o.setFunc(3),ge(!1),_e(1),ce(e.CULL_FACE),me(0);function ce(t){u[t]!==!0&&(e.enable(t),u[t]=!0)}function le(t){u[t]!==!1&&(e.disable(t),u[t]=!1)}function ue(t,n){return f[t]===n?!1:(e.bindFramebuffer(t,n),f[t]=n,t===e.DRAW_FRAMEBUFFER&&(f[e.FRAMEBUFFER]=n),t===e.FRAMEBUFFER&&(f[e.DRAW_FRAMEBUFFER]=n),!0)}function de(t,n){let r=m,i=!1;if(t){r=p.get(n),r===void 0&&(r=[],p.set(n,r));let a=t.textures;if(r.length!==a.length||r[0]!==e.COLOR_ATTACHMENT0){for(let t=0,n=a.length;t<n;t++)r[t]=e.COLOR_ATTACHMENT0+t;r.length=a.length,i=!0}}else r[0]!==e.BACK&&(r[0]=e.BACK,i=!0);i&&e.drawBuffers(r)}function fe(t){return h===t?!1:(e.useProgram(t),h=t,!0)}let pe={100:e.FUNC_ADD,101:e.FUNC_SUBTRACT,102:e.FUNC_REVERSE_SUBTRACT};pe[103]=e.MIN,pe[104]=e.MAX;let I={200:e.ZERO,201:e.ONE,202:e.SRC_COLOR,204:e.SRC_ALPHA,210:e.SRC_ALPHA_SATURATE,208:e.DST_COLOR,206:e.DST_ALPHA,203:e.ONE_MINUS_SRC_COLOR,205:e.ONE_MINUS_SRC_ALPHA,209:e.ONE_MINUS_DST_COLOR,207:e.ONE_MINUS_DST_ALPHA,211:e.CONSTANT_COLOR,212:e.ONE_MINUS_CONSTANT_COLOR,213:e.CONSTANT_ALPHA,214:e.ONE_MINUS_CONSTANT_ALPHA};function me(t,n,r,i,a,o,s,c,l,u){if(t===0){g===!0&&(le(e.BLEND),g=!1);return}if(g===!1&&(ce(e.BLEND),g=!0),t!==5){if(t!==_||u!==E){if((v!==100||x!==100)&&(e.blendEquation(e.FUNC_ADD),v=100,x=100),u)switch(t){case 1:e.blendFuncSeparate(e.ONE,e.ONE_MINUS_SRC_ALPHA,e.ONE,e.ONE_MINUS_SRC_ALPHA);break;case 2:e.blendFunc(e.ONE,e.ONE);break;case 3:e.blendFuncSeparate(e.ZERO,e.ONE_MINUS_SRC_COLOR,e.ZERO,e.ONE);break;case 4:e.blendFuncSeparate(e.DST_COLOR,e.ONE_MINUS_SRC_ALPHA,e.ZERO,e.ONE);break;default:X(`WebGLState: Invalid blending: `,t);break}else switch(t){case 1:e.blendFuncSeparate(e.SRC_ALPHA,e.ONE_MINUS_SRC_ALPHA,e.ONE,e.ONE_MINUS_SRC_ALPHA);break;case 2:e.blendFuncSeparate(e.SRC_ALPHA,e.ONE,e.ONE,e.ONE);break;case 3:X(`WebGLState: SubtractiveBlending requires material.premultipliedAlpha = true`);break;case 4:X(`WebGLState: MultiplyBlending requires material.premultipliedAlpha = true`);break;default:X(`WebGLState: Invalid blending: `,t);break}y=null,b=null,S=null,C=null,w.set(0,0,0),T=0,_=t,E=u}return}a||=n,o||=r,s||=i,(n!==v||a!==x)&&(e.blendEquationSeparate(pe[n],pe[a]),v=n,x=a),(r!==y||i!==b||o!==S||s!==C)&&(e.blendFuncSeparate(I[r],I[i],I[o],I[s]),y=r,b=i,S=o,C=s),(c.equals(w)===!1||l!==T)&&(e.blendColor(c.r,c.g,c.b,l),w.copy(c),T=l),_=t,E=!1}function he(t,n){t.side===2?le(e.CULL_FACE):ce(e.CULL_FACE);let r=t.side===1;n&&(r=!r),ge(r),t.blending===1&&t.transparent===!1?me(0):me(t.blending,t.blendEquation,t.blendSrc,t.blendDst,t.blendEquationAlpha,t.blendSrcAlpha,t.blendDstAlpha,t.blendColor,t.blendAlpha,t.premultipliedAlpha),o.setFunc(t.depthFunc),o.setTest(t.depthTest),o.setMask(t.depthWrite),a.setMask(t.colorWrite);let i=t.stencilWrite;s.setTest(i),i&&(s.setMask(t.stencilWriteMask),s.setFunc(t.stencilFunc,t.stencilRef,t.stencilFuncMask),s.setOp(t.stencilFail,t.stencilZFail,t.stencilZPass)),ye(t.polygonOffset,t.polygonOffsetFactor,t.polygonOffsetUnits),t.alphaToCoverage===!0?ce(e.SAMPLE_ALPHA_TO_COVERAGE):le(e.SAMPLE_ALPHA_TO_COVERAGE)}function ge(t){D!==t&&(t?e.frontFace(e.CW):e.frontFace(e.CCW),D=t)}function _e(t){t===0?le(e.CULL_FACE):(ce(e.CULL_FACE),t!==O&&(t===1?e.cullFace(e.BACK):t===2?e.cullFace(e.FRONT):e.cullFace(e.FRONT_AND_BACK))),O=t}function ve(t){t!==k&&(N&&e.lineWidth(t),k=t)}function ye(t,n,r){t?(ce(e.POLYGON_OFFSET_FILL),(A!==n||j!==r)&&(A=n,j=r,o.getReversed()&&(n=-n),e.polygonOffset(n,r))):le(e.POLYGON_OFFSET_FILL)}function be(t){t?ce(e.SCISSOR_TEST):le(e.SCISSOR_TEST)}function L(t){t===void 0&&(t=e.TEXTURE0+M-1),te!==t&&(e.activeTexture(t),te=t)}function xe(t,n,r){r===void 0&&(r=te===null?e.TEXTURE0+M-1:te);let i=ne[r];i===void 0&&(i={type:void 0,texture:void 0},ne[r]=i),(i.type!==t||i.texture!==n)&&(te!==r&&(e.activeTexture(r),te=r),e.bindTexture(t,n||se[t]),i.type=t,i.texture=n)}function Se(){let t=ne[te];t!==void 0&&t.type!==void 0&&(e.bindTexture(t.type,null),t.type=void 0,t.texture=void 0)}function Ce(){try{e.compressedTexImage2D(...arguments)}catch(e){X(`WebGLState:`,e)}}function R(){try{e.compressedTexImage3D(...arguments)}catch(e){X(`WebGLState:`,e)}}function we(){try{e.texSubImage2D(...arguments)}catch(e){X(`WebGLState:`,e)}}function z(){try{e.texSubImage3D(...arguments)}catch(e){X(`WebGLState:`,e)}}function Te(){try{e.compressedTexSubImage2D(...arguments)}catch(e){X(`WebGLState:`,e)}}function Ee(){try{e.compressedTexSubImage3D(...arguments)}catch(e){X(`WebGLState:`,e)}}function De(){try{e.texStorage2D(...arguments)}catch(e){X(`WebGLState:`,e)}}function B(){try{e.texStorage3D(...arguments)}catch(e){X(`WebGLState:`,e)}}function Oe(){try{e.texImage2D(...arguments)}catch(e){X(`WebGLState:`,e)}}function ke(){try{e.texImage3D(...arguments)}catch(e){X(`WebGLState:`,e)}}function Ae(t){return d[t]===void 0?e.getParameter(t):d[t]}function je(t,n){d[t]!==n&&(e.pixelStorei(t,n),d[t]=n)}function V(t){ae.equals(t)===!1&&(e.scissor(t.x,t.y,t.z,t.w),ae.copy(t))}function H(t){F.equals(t)===!1&&(e.viewport(t.x,t.y,t.z,t.w),F.copy(t))}function Me(t,n){let r=l.get(n);r===void 0&&(r=new WeakMap,l.set(n,r));let i=r.get(t);i===void 0&&(i=e.getUniformBlockIndex(n,t.name),r.set(t,i))}function Ne(t,n){let r=l.get(n).get(t);c.get(n)!==r&&(e.uniformBlockBinding(n,r,t.__bindingPointIndex),c.set(n,r))}function Pe(){e.disable(e.BLEND),e.disable(e.CULL_FACE),e.disable(e.DEPTH_TEST),e.disable(e.POLYGON_OFFSET_FILL),e.disable(e.SCISSOR_TEST),e.disable(e.STENCIL_TEST),e.disable(e.SAMPLE_ALPHA_TO_COVERAGE),e.blendEquation(e.FUNC_ADD),e.blendFunc(e.ONE,e.ZERO),e.blendFuncSeparate(e.ONE,e.ZERO,e.ONE,e.ZERO),e.blendColor(0,0,0,0),e.colorMask(!0,!0,!0,!0),e.clearColor(0,0,0,0),e.depthMask(!0),e.depthFunc(e.LESS),o.setReversed(!1),e.clearDepth(1),e.stencilMask(4294967295),e.stencilFunc(e.ALWAYS,0,4294967295),e.stencilOp(e.KEEP,e.KEEP,e.KEEP),e.clearStencil(0),e.cullFace(e.BACK),e.frontFace(e.CCW),e.polygonOffset(0,0),e.activeTexture(e.TEXTURE0),e.bindFramebuffer(e.FRAMEBUFFER,null),e.bindFramebuffer(e.DRAW_FRAMEBUFFER,null),e.bindFramebuffer(e.READ_FRAMEBUFFER,null),e.useProgram(null),e.lineWidth(1),e.scissor(0,0,e.canvas.width,e.canvas.height),e.viewport(0,0,e.canvas.width,e.canvas.height),e.pixelStorei(e.PACK_ALIGNMENT,4),e.pixelStorei(e.UNPACK_ALIGNMENT,4),e.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,!1),e.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,!1),e.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,e.BROWSER_DEFAULT_WEBGL),e.pixelStorei(e.PACK_ROW_LENGTH,0),e.pixelStorei(e.PACK_SKIP_PIXELS,0),e.pixelStorei(e.PACK_SKIP_ROWS,0),e.pixelStorei(e.UNPACK_ROW_LENGTH,0),e.pixelStorei(e.UNPACK_IMAGE_HEIGHT,0),e.pixelStorei(e.UNPACK_SKIP_PIXELS,0),e.pixelStorei(e.UNPACK_SKIP_ROWS,0),e.pixelStorei(e.UNPACK_SKIP_IMAGES,0),u={},d={},te=null,ne={},f={},p=new WeakMap,m=[],h=null,g=!1,_=null,v=null,y=null,b=null,x=null,S=null,C=null,w=new ym(0,0,0),T=0,E=!1,D=null,O=null,k=null,A=null,j=null,ae.set(0,0,e.canvas.width,e.canvas.height),F.set(0,0,e.canvas.width,e.canvas.height),a.reset(),o.reset(),s.reset()}return{buffers:{color:a,depth:o,stencil:s},enable:ce,disable:le,bindFramebuffer:ue,drawBuffers:de,useProgram:fe,setBlending:me,setMaterial:he,setFlipSided:ge,setCullFace:_e,setLineWidth:ve,setPolygonOffset:ye,setScissorTest:be,activeTexture:L,bindTexture:xe,unbindTexture:Se,compressedTexImage2D:Ce,compressedTexImage3D:R,texImage2D:Oe,texImage3D:ke,pixelStorei:je,getParameter:Ae,updateUBOMapping:Me,uniformBlockBinding:Ne,texStorage2D:De,texStorage3D:B,texSubImage2D:we,texSubImage3D:z,compressedTexSubImage2D:Te,compressedTexSubImage3D:Ee,scissor:V,viewport:H,reset:Pe}}function Ob(e,t,n,r,i,a,o){let s=t.has(`WEBGL_multisampled_render_to_texture`)?t.get(`WEBGL_multisampled_render_to_texture`):null,c=typeof navigator>`u`?!1:/OculusBrowser/g.test(navigator.userAgent),l=new mp,u=new WeakMap,d=new Set,f,p=new WeakMap,m=!1;try{m=typeof OffscreenCanvas<`u`&&new OffscreenCanvas(1,1).getContext(`2d`)!==null}catch{}function h(e,t){return m?new OffscreenCanvas(e,t):Yf(`canvas`)}function g(e,t,n){let r=1,i=Ce(e);if((i.width>n||i.height>n)&&(r=n/Math.max(i.width,i.height)),r<1)if(typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap||typeof VideoFrame<`u`&&e instanceof VideoFrame){let n=Math.floor(r*i.width),a=Math.floor(r*i.height);f===void 0&&(f=h(n,a));let o=t?h(n,a):f;return o.width=n,o.height=a,o.getContext(`2d`).drawImage(e,0,0,n,a),Y(`WebGLRenderer: Texture has been resized from (`+i.width+`x`+i.height+`) to (`+n+`x`+a+`).`),o}else return`data`in e&&Y(`WebGLRenderer: Image in DataTexture is too big (`+i.width+`x`+i.height+`).`),e;return e}function _(e){return e.generateMipmaps}function v(t){e.generateMipmap(t)}function y(t){return t.isWebGLCubeRenderTarget?e.TEXTURE_CUBE_MAP:t.isWebGL3DRenderTarget?e.TEXTURE_3D:t.isWebGLArrayRenderTarget||t.isCompressedArrayTexture?e.TEXTURE_2D_ARRAY:e.TEXTURE_2D}function b(n,r,i,a,o,s=!1){if(n!==null){if(e[n]!==void 0)return e[n];Y(`WebGLRenderer: Attempt to use non-existing WebGL internal format '`+n+`'`)}let c;a&&(c=t.get(`EXT_texture_norm16`),c||Y(`WebGLRenderer: Unable to use normalized textures without EXT_texture_norm16 extension`));let l=r;if(r===e.RED&&(i===e.FLOAT&&(l=e.R32F),i===e.HALF_FLOAT&&(l=e.R16F),i===e.UNSIGNED_BYTE&&(l=e.R8),i===e.UNSIGNED_SHORT&&c&&(l=c.R16_EXT),i===e.SHORT&&c&&(l=c.R16_SNORM_EXT)),r===e.RED_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.R8UI),i===e.UNSIGNED_SHORT&&(l=e.R16UI),i===e.UNSIGNED_INT&&(l=e.R32UI),i===e.BYTE&&(l=e.R8I),i===e.SHORT&&(l=e.R16I),i===e.INT&&(l=e.R32I)),r===e.RG&&(i===e.FLOAT&&(l=e.RG32F),i===e.HALF_FLOAT&&(l=e.RG16F),i===e.UNSIGNED_BYTE&&(l=e.RG8),i===e.UNSIGNED_SHORT&&c&&(l=c.RG16_EXT),i===e.SHORT&&c&&(l=c.RG16_SNORM_EXT)),r===e.RG_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RG8UI),i===e.UNSIGNED_SHORT&&(l=e.RG16UI),i===e.UNSIGNED_INT&&(l=e.RG32UI),i===e.BYTE&&(l=e.RG8I),i===e.SHORT&&(l=e.RG16I),i===e.INT&&(l=e.RG32I)),r===e.RGB_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RGB8UI),i===e.UNSIGNED_SHORT&&(l=e.RGB16UI),i===e.UNSIGNED_INT&&(l=e.RGB32UI),i===e.BYTE&&(l=e.RGB8I),i===e.SHORT&&(l=e.RGB16I),i===e.INT&&(l=e.RGB32I)),r===e.RGBA_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RGBA8UI),i===e.UNSIGNED_SHORT&&(l=e.RGBA16UI),i===e.UNSIGNED_INT&&(l=e.RGBA32UI),i===e.BYTE&&(l=e.RGBA8I),i===e.SHORT&&(l=e.RGBA16I),i===e.INT&&(l=e.RGBA32I)),r===e.RGB&&(i===e.UNSIGNED_SHORT&&c&&(l=c.RGB16_EXT),i===e.SHORT&&c&&(l=c.RGB16_SNORM_EXT),i===e.UNSIGNED_INT_5_9_9_9_REV&&(l=e.RGB9_E5),i===e.UNSIGNED_INT_10F_11F_11F_REV&&(l=e.R11F_G11F_B10F)),r===e.RGBA){let t=s?Hf:Sp.getTransfer(o);i===e.FLOAT&&(l=e.RGBA32F),i===e.HALF_FLOAT&&(l=e.RGBA16F),i===e.UNSIGNED_BYTE&&(l=t===`srgb`?e.SRGB8_ALPHA8:e.RGBA8),i===e.UNSIGNED_SHORT&&c&&(l=c.RGBA16_EXT),i===e.SHORT&&c&&(l=c.RGBA16_SNORM_EXT),i===e.UNSIGNED_SHORT_4_4_4_4&&(l=e.RGBA4),i===e.UNSIGNED_SHORT_5_5_5_1&&(l=e.RGB5_A1)}return(l===e.R16F||l===e.R32F||l===e.RG16F||l===e.RG32F||l===e.RGBA16F||l===e.RGBA32F)&&t.get(`EXT_color_buffer_float`),l}function x(t,n){let r;return t?n===null||n===1014||n===1020?r=e.DEPTH24_STENCIL8:n===1015?r=e.DEPTH32F_STENCIL8:n===1012&&(r=e.DEPTH24_STENCIL8,Y(`DepthTexture: 16 bit depth attachment is not supported with stencil. Using 24-bit attachment.`)):n===null||n===1014||n===1020?r=e.DEPTH_COMPONENT24:n===1015?r=e.DEPTH_COMPONENT32F:n===1012&&(r=e.DEPTH_COMPONENT16),r}function S(e,t){return _(e)===!0||e.isFramebufferTexture&&e.minFilter!==1003&&e.minFilter!==1006?Math.log2(Math.max(t.width,t.height))+1:e.mipmaps!==void 0&&e.mipmaps.length>0?e.mipmaps.length:e.isCompressedTexture&&Array.isArray(e.image)?t.mipmaps.length:1}function C(e){let t=e.target;t.removeEventListener(`dispose`,C),T(t),t.isVideoTexture&&u.delete(t),t.isHTMLTexture&&d.delete(t)}function w(e){let t=e.target;t.removeEventListener(`dispose`,w),D(t)}function T(e){let t=r.get(e);if(t.__webglInit===void 0)return;let n=e.source,i=p.get(n);if(i){let r=i[t.__cacheKey];r.usedTimes--,r.usedTimes===0&&E(e),Object.keys(i).length===0&&p.delete(n)}r.remove(e)}function E(t){let n=r.get(t);e.deleteTexture(n.__webglTexture);let i=t.source,a=p.get(i);delete a[n.__cacheKey],o.memory.textures--}function D(t){let n=r.get(t);if(t.depthTexture&&(t.depthTexture.dispose(),r.remove(t.depthTexture)),t.isWebGLCubeRenderTarget)for(let t=0;t<6;t++){if(Array.isArray(n.__webglFramebuffer[t]))for(let r=0;r<n.__webglFramebuffer[t].length;r++)e.deleteFramebuffer(n.__webglFramebuffer[t][r]);else e.deleteFramebuffer(n.__webglFramebuffer[t]);n.__webglDepthbuffer&&e.deleteRenderbuffer(n.__webglDepthbuffer[t])}else{if(Array.isArray(n.__webglFramebuffer))for(let t=0;t<n.__webglFramebuffer.length;t++)e.deleteFramebuffer(n.__webglFramebuffer[t]);else e.deleteFramebuffer(n.__webglFramebuffer);if(n.__webglDepthbuffer&&e.deleteRenderbuffer(n.__webglDepthbuffer),n.__webglMultisampledFramebuffer&&e.deleteFramebuffer(n.__webglMultisampledFramebuffer),n.__webglColorRenderbuffer)for(let t=0;t<n.__webglColorRenderbuffer.length;t++)n.__webglColorRenderbuffer[t]&&e.deleteRenderbuffer(n.__webglColorRenderbuffer[t]);n.__webglDepthRenderbuffer&&e.deleteRenderbuffer(n.__webglDepthRenderbuffer)}let i=t.textures;for(let t=0,n=i.length;t<n;t++){let n=r.get(i[t]);n.__webglTexture&&(e.deleteTexture(n.__webglTexture),o.memory.textures--),r.remove(i[t])}r.remove(t)}let O=0;function k(){O=0}function A(){return O}function j(e){O=e}function M(){let e=O;return e>=i.maxTextures&&Y(`WebGLTextures: Trying to use `+e+` texture units while this GPU supports only `+i.maxTextures),O+=1,e}function N(e){let t=[];return t.push(e.wrapS),t.push(e.wrapT),t.push(e.wrapR||0),t.push(e.magFilter),t.push(e.minFilter),t.push(e.anisotropy),t.push(e.internalFormat),t.push(e.format),t.push(e.type),t.push(e.generateMipmaps),t.push(e.premultiplyAlpha),t.push(e.flipY),t.push(e.unpackAlignment),t.push(e.colorSpace),t.join()}function P(t,i){let a=r.get(t);if(t.isVideoTexture&&xe(t),t.isRenderTargetTexture===!1&&t.isExternalTexture!==!0&&t.version>0&&a.__version!==t.version){let e=t.image;if(e===null)Y(`WebGLRenderer: Texture marked for update but no image data found.`);else if(e.complete===!1)Y(`WebGLRenderer: Texture marked for update but image is incomplete`);else{le(a,t,i);return}}else t.isExternalTexture&&(a.__webglTexture=t.sourceTexture?t.sourceTexture:null);n.bindTexture(e.TEXTURE_2D,a.__webglTexture,e.TEXTURE0+i)}function ee(t,i){let a=r.get(t);if(t.isRenderTargetTexture===!1&&t.version>0&&a.__version!==t.version){le(a,t,i);return}else t.isExternalTexture&&(a.__webglTexture=t.sourceTexture?t.sourceTexture:null);n.bindTexture(e.TEXTURE_2D_ARRAY,a.__webglTexture,e.TEXTURE0+i)}function te(t,i){let a=r.get(t);if(t.isRenderTargetTexture===!1&&t.version>0&&a.__version!==t.version){le(a,t,i);return}n.bindTexture(e.TEXTURE_3D,a.__webglTexture,e.TEXTURE0+i)}function ne(t,i){let a=r.get(t);if(t.isCubeDepthTexture!==!0&&t.version>0&&a.__version!==t.version){ue(a,t,i);return}n.bindTexture(e.TEXTURE_CUBE_MAP,a.__webglTexture,e.TEXTURE0+i)}let re={[_d]:e.REPEAT,[vd]:e.CLAMP_TO_EDGE,[yd]:e.MIRRORED_REPEAT},ie={[bd]:e.NEAREST,[xd]:e.NEAREST_MIPMAP_NEAREST,[Sd]:e.NEAREST_MIPMAP_LINEAR,[Cd]:e.LINEAR,[wd]:e.LINEAR_MIPMAP_NEAREST,[Td]:e.LINEAR_MIPMAP_LINEAR},ae={512:e.NEVER,519:e.ALWAYS,513:e.LESS,515:e.LEQUAL,514:e.EQUAL,518:e.GEQUAL,516:e.GREATER,517:e.NOTEQUAL};function F(n,a){if(a.type===1015&&t.has(`OES_texture_float_linear`)===!1&&(a.magFilter===1006||a.magFilter===1007||a.magFilter===1005||a.magFilter===1008||a.minFilter===1006||a.minFilter===1007||a.minFilter===1005||a.minFilter===1008)&&Y(`WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device.`),e.texParameteri(n,e.TEXTURE_WRAP_S,re[a.wrapS]),e.texParameteri(n,e.TEXTURE_WRAP_T,re[a.wrapT]),(n===e.TEXTURE_3D||n===e.TEXTURE_2D_ARRAY)&&e.texParameteri(n,e.TEXTURE_WRAP_R,re[a.wrapR]),e.texParameteri(n,e.TEXTURE_MAG_FILTER,ie[a.magFilter]),e.texParameteri(n,e.TEXTURE_MIN_FILTER,ie[a.minFilter]),a.compareFunction&&(e.texParameteri(n,e.TEXTURE_COMPARE_MODE,e.COMPARE_REF_TO_TEXTURE),e.texParameteri(n,e.TEXTURE_COMPARE_FUNC,ae[a.compareFunction])),t.has(`EXT_texture_filter_anisotropic`)===!0){if(a.magFilter===1003||a.minFilter!==1005&&a.minFilter!==1008||a.type===1015&&t.has(`OES_texture_float_linear`)===!1)return;if(a.anisotropy>1||r.get(a).__currentAnisotropy){let o=t.get(`EXT_texture_filter_anisotropic`);e.texParameterf(n,o.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(a.anisotropy,i.getMaxAnisotropy())),r.get(a).__currentAnisotropy=a.anisotropy}}}function oe(t,n){let r=!1;t.__webglInit===void 0&&(t.__webglInit=!0,n.addEventListener(`dispose`,C));let i=n.source,a=p.get(i);a===void 0&&(a={},p.set(i,a));let s=N(n);if(s!==t.__cacheKey){a[s]===void 0&&(a[s]={texture:e.createTexture(),usedTimes:0},o.memory.textures++,r=!0),a[s].usedTimes++;let i=a[t.__cacheKey];i!==void 0&&(a[t.__cacheKey].usedTimes--,i.usedTimes===0&&E(n)),t.__cacheKey=s,t.__webglTexture=a[s].texture}return r}function se(e,t,n){return Math.floor(Math.floor(e/n)/t)}function ce(t,r,i,a){let o=t.updateRanges;if(o.length===0)n.texSubImage2D(e.TEXTURE_2D,0,0,0,r.width,r.height,i,a,r.data);else{o.sort((e,t)=>e.start-t.start);let s=0;for(let e=1;e<o.length;e++){let t=o[s],n=o[e],i=t.start+t.count,a=se(n.start,r.width,4),c=se(t.start,r.width,4);n.start<=i+1&&a===c&&se(n.start+n.count-1,r.width,4)===a?t.count=Math.max(t.count,n.start+n.count-t.start):(++s,o[s]=n)}o.length=s+1;let c=n.getParameter(e.UNPACK_ROW_LENGTH),l=n.getParameter(e.UNPACK_SKIP_PIXELS),u=n.getParameter(e.UNPACK_SKIP_ROWS);n.pixelStorei(e.UNPACK_ROW_LENGTH,r.width);for(let t=0,s=o.length;t<s;t++){let s=o[t],c=Math.floor(s.start/4),l=Math.ceil(s.count/4),u=c%r.width,d=Math.floor(c/r.width),f=l;n.pixelStorei(e.UNPACK_SKIP_PIXELS,u),n.pixelStorei(e.UNPACK_SKIP_ROWS,d),n.texSubImage2D(e.TEXTURE_2D,0,u,d,f,1,i,a,r.data)}t.clearUpdateRanges(),n.pixelStorei(e.UNPACK_ROW_LENGTH,c),n.pixelStorei(e.UNPACK_SKIP_PIXELS,l),n.pixelStorei(e.UNPACK_SKIP_ROWS,u)}}function le(t,o,s){let c=e.TEXTURE_2D;(o.isDataArrayTexture||o.isCompressedArrayTexture)&&(c=e.TEXTURE_2D_ARRAY),o.isData3DTexture&&(c=e.TEXTURE_3D);let l=oe(t,o),u=o.source;n.bindTexture(c,t.__webglTexture,e.TEXTURE0+s);let f=r.get(u);if(u.version!==f.__version||l===!0){if(n.activeTexture(e.TEXTURE0+s),!(typeof ImageBitmap<`u`&&o.image instanceof ImageBitmap)){let t=Sp.getPrimaries(Sp.workingColorSpace),r=o.colorSpace===``?null:Sp.getPrimaries(o.colorSpace),i=o.colorSpace===``||t===r?e.NONE:e.BROWSER_DEFAULT_WEBGL;n.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,o.flipY),n.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,o.premultiplyAlpha),n.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,i)}n.pixelStorei(e.UNPACK_ALIGNMENT,o.unpackAlignment);let t=g(o.image,!1,i.maxTextureSize);t=Se(o,t);let r=a.convert(o.format,o.colorSpace),p=a.convert(o.type),m=b(o.internalFormat,r,p,o.normalized,o.colorSpace,o.isVideoTexture);F(c,o);let h,y=o.mipmaps,C=o.isVideoTexture!==!0,w=f.__version===void 0||l===!0,T=u.dataReady,E=S(o,t);if(o.isDepthTexture)m=x(o.format===Ud,o.type),w&&(C?n.texStorage2D(e.TEXTURE_2D,1,m,t.width,t.height):n.texImage2D(e.TEXTURE_2D,0,m,t.width,t.height,0,r,p,null));else if(o.isDataTexture)if(y.length>0){C&&w&&n.texStorage2D(e.TEXTURE_2D,E,m,y[0].width,y[0].height);for(let t=0,i=y.length;t<i;t++)h=y[t],C?T&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,h.width,h.height,r,p,h.data):n.texImage2D(e.TEXTURE_2D,t,m,h.width,h.height,0,r,p,h.data);o.generateMipmaps=!1}else C?(w&&n.texStorage2D(e.TEXTURE_2D,E,m,t.width,t.height),T&&ce(o,t,r,p)):n.texImage2D(e.TEXTURE_2D,0,m,t.width,t.height,0,r,p,t.data);else if(o.isCompressedTexture)if(o.isCompressedArrayTexture){C&&w&&n.texStorage3D(e.TEXTURE_2D_ARRAY,E,m,y[0].width,y[0].height,t.depth);for(let i=0,a=y.length;i<a;i++)if(h=y[i],o.format!==1023)if(r!==null)if(C){if(T)if(o.layerUpdates.size>0){let t=C_(h.width,h.height,o.format,o.type);for(let a of o.layerUpdates){let o=h.data.subarray(a*t/h.data.BYTES_PER_ELEMENT,(a+1)*t/h.data.BYTES_PER_ELEMENT);n.compressedTexSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,a,h.width,h.height,1,r,o)}o.clearLayerUpdates()}else n.compressedTexSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,0,h.width,h.height,t.depth,r,h.data)}else n.compressedTexImage3D(e.TEXTURE_2D_ARRAY,i,m,h.width,h.height,t.depth,0,h.data,0,0);else Y(`WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()`);else C?T&&n.texSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,0,h.width,h.height,t.depth,r,p,h.data):n.texImage3D(e.TEXTURE_2D_ARRAY,i,m,h.width,h.height,t.depth,0,r,p,h.data)}else{C&&w&&n.texStorage2D(e.TEXTURE_2D,E,m,y[0].width,y[0].height);for(let t=0,i=y.length;t<i;t++)h=y[t],o.format===1023?C?T&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,h.width,h.height,r,p,h.data):n.texImage2D(e.TEXTURE_2D,t,m,h.width,h.height,0,r,p,h.data):r===null?Y(`WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()`):C?T&&n.compressedTexSubImage2D(e.TEXTURE_2D,t,0,0,h.width,h.height,r,h.data):n.compressedTexImage2D(e.TEXTURE_2D,t,m,h.width,h.height,0,h.data)}else if(o.isDataArrayTexture)if(C){if(w&&n.texStorage3D(e.TEXTURE_2D_ARRAY,E,m,t.width,t.height,t.depth),T)if(o.layerUpdates.size>0){let i=C_(t.width,t.height,o.format,o.type);for(let a of o.layerUpdates){let o=t.data.subarray(a*i/t.data.BYTES_PER_ELEMENT,(a+1)*i/t.data.BYTES_PER_ELEMENT);n.texSubImage3D(e.TEXTURE_2D_ARRAY,0,0,0,a,t.width,t.height,1,r,p,o)}o.clearLayerUpdates()}else n.texSubImage3D(e.TEXTURE_2D_ARRAY,0,0,0,0,t.width,t.height,t.depth,r,p,t.data)}else n.texImage3D(e.TEXTURE_2D_ARRAY,0,m,t.width,t.height,t.depth,0,r,p,t.data);else if(o.isData3DTexture)C?(w&&n.texStorage3D(e.TEXTURE_3D,E,m,t.width,t.height,t.depth),T&&n.texSubImage3D(e.TEXTURE_3D,0,0,0,0,t.width,t.height,t.depth,r,p,t.data)):n.texImage3D(e.TEXTURE_3D,0,m,t.width,t.height,t.depth,0,r,p,t.data);else if(o.isFramebufferTexture){if(w)if(C)n.texStorage2D(e.TEXTURE_2D,E,m,t.width,t.height);else{let i=t.width,a=t.height;for(let t=0;t<E;t++)n.texImage2D(e.TEXTURE_2D,t,m,i,a,0,r,p,null),i>>=1,a>>=1}}else if(o.isHTMLTexture){if(`texElementImage2D`in e){let n=e.canvas;if(n.hasAttribute(`layoutsubtree`)||n.setAttribute(`layoutsubtree`,`true`),t.parentNode!==n){n.appendChild(t),d.add(o),n.onpaint=e=>{let t=e.changedElements;for(let e of d)t.includes(e.image)&&(e.needsUpdate=!0)},n.requestPaint();return}if(e.texElementImage2D.length===3)e.texElementImage2D(e.TEXTURE_2D,e.RGBA8,t);else{let n=e.RGBA,r=e.RGBA,i=e.UNSIGNED_BYTE;e.texElementImage2D(e.TEXTURE_2D,0,n,r,i,t)}e.texParameteri(e.TEXTURE_2D,e.TEXTURE_MIN_FILTER,e.LINEAR),e.texParameteri(e.TEXTURE_2D,e.TEXTURE_WRAP_S,e.CLAMP_TO_EDGE),e.texParameteri(e.TEXTURE_2D,e.TEXTURE_WRAP_T,e.CLAMP_TO_EDGE)}}else if(y.length>0){if(C&&w){let t=Ce(y[0]);n.texStorage2D(e.TEXTURE_2D,E,m,t.width,t.height)}for(let t=0,i=y.length;t<i;t++)h=y[t],C?T&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,r,p,h):n.texImage2D(e.TEXTURE_2D,t,m,r,p,h);o.generateMipmaps=!1}else if(C){if(w){let r=Ce(t);n.texStorage2D(e.TEXTURE_2D,E,m,r.width,r.height)}T&&n.texSubImage2D(e.TEXTURE_2D,0,0,0,r,p,t)}else n.texImage2D(e.TEXTURE_2D,0,m,r,p,t);_(o)&&v(c),f.__version=u.version,o.onUpdate&&o.onUpdate(o)}t.__version=o.version}function ue(t,o,s){if(o.image.length!==6)return;let c=oe(t,o),l=o.source;n.bindTexture(e.TEXTURE_CUBE_MAP,t.__webglTexture,e.TEXTURE0+s);let u=r.get(l);if(l.version!==u.__version||c===!0){n.activeTexture(e.TEXTURE0+s);let t=Sp.getPrimaries(Sp.workingColorSpace),r=o.colorSpace===``?null:Sp.getPrimaries(o.colorSpace),d=o.colorSpace===``||t===r?e.NONE:e.BROWSER_DEFAULT_WEBGL;n.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,o.flipY),n.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,o.premultiplyAlpha),n.pixelStorei(e.UNPACK_ALIGNMENT,o.unpackAlignment),n.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,d);let f=o.isCompressedTexture||o.image[0].isCompressedTexture,p=o.image[0]&&o.image[0].isDataTexture,m=[];for(let e=0;e<6;e++)!f&&!p?m[e]=g(o.image[e],!0,i.maxCubemapSize):m[e]=p?o.image[e].image:o.image[e],m[e]=Se(o,m[e]);let h=m[0],y=a.convert(o.format,o.colorSpace),x=a.convert(o.type),C=b(o.internalFormat,y,x,o.normalized,o.colorSpace),w=o.isVideoTexture!==!0,T=u.__version===void 0||c===!0,E=l.dataReady,D=S(o,h);F(e.TEXTURE_CUBE_MAP,o);let O;if(f){w&&T&&n.texStorage2D(e.TEXTURE_CUBE_MAP,D,C,h.width,h.height);for(let t=0;t<6;t++){O=m[t].mipmaps;for(let r=0;r<O.length;r++){let i=O[r];o.format===1023?w?E&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,0,0,i.width,i.height,y,x,i.data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,C,i.width,i.height,0,y,x,i.data):y===null?Y(`WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()`):w?E&&n.compressedTexSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,0,0,i.width,i.height,y,i.data):n.compressedTexImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,C,i.width,i.height,0,i.data)}}}else{if(O=o.mipmaps,w&&T){O.length>0&&D++;let t=Ce(m[0]);n.texStorage2D(e.TEXTURE_CUBE_MAP,D,C,t.width,t.height)}for(let t=0;t<6;t++)if(p){w?E&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,0,0,m[t].width,m[t].height,y,x,m[t].data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,C,m[t].width,m[t].height,0,y,x,m[t].data);for(let r=0;r<O.length;r++){let i=O[r].image[t].image;w?E&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,0,0,i.width,i.height,y,x,i.data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,C,i.width,i.height,0,y,x,i.data)}}else{w?E&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,0,0,y,x,m[t]):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,C,y,x,m[t]);for(let r=0;r<O.length;r++){let i=O[r];w?E&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,0,0,y,x,i.image[t]):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,C,y,x,i.image[t])}}}_(o)&&v(e.TEXTURE_CUBE_MAP),u.__version=l.version,o.onUpdate&&o.onUpdate(o)}t.__version=o.version}function de(t,i,o,c,l,u){let d=a.convert(o.format,o.colorSpace),f=a.convert(o.type),p=b(o.internalFormat,d,f,o.normalized,o.colorSpace),m=r.get(i),h=r.get(o);if(h.__renderTarget=i,!m.__hasExternalTextures){let t=Math.max(1,i.width>>u),r=Math.max(1,i.height>>u);l===e.TEXTURE_3D||l===e.TEXTURE_2D_ARRAY?n.texImage3D(l,u,p,t,r,i.depth,0,d,f,null):n.texImage2D(l,u,p,t,r,0,d,f,null)}n.bindFramebuffer(e.FRAMEBUFFER,t),L(i)?s.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,c,l,h.__webglTexture,0,be(i)):(l===e.TEXTURE_2D||l>=e.TEXTURE_CUBE_MAP_POSITIVE_X&&l<=e.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&e.framebufferTexture2D(e.FRAMEBUFFER,c,l,h.__webglTexture,u),n.bindFramebuffer(e.FRAMEBUFFER,null)}function fe(t,n,r){if(e.bindRenderbuffer(e.RENDERBUFFER,t),n.depthBuffer){let i=n.depthTexture,a=i&&i.isDepthTexture?i.type:null,o=x(n.stencilBuffer,a),c=n.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;L(n)?s.renderbufferStorageMultisampleEXT(e.RENDERBUFFER,be(n),o,n.width,n.height):r?e.renderbufferStorageMultisample(e.RENDERBUFFER,be(n),o,n.width,n.height):e.renderbufferStorage(e.RENDERBUFFER,o,n.width,n.height),e.framebufferRenderbuffer(e.FRAMEBUFFER,c,e.RENDERBUFFER,t)}else{let t=n.textures;for(let i=0;i<t.length;i++){let o=t[i],c=a.convert(o.format,o.colorSpace),l=a.convert(o.type),u=b(o.internalFormat,c,l,o.normalized,o.colorSpace);L(n)?s.renderbufferStorageMultisampleEXT(e.RENDERBUFFER,be(n),u,n.width,n.height):r?e.renderbufferStorageMultisample(e.RENDERBUFFER,be(n),u,n.width,n.height):e.renderbufferStorage(e.RENDERBUFFER,u,n.width,n.height)}}e.bindRenderbuffer(e.RENDERBUFFER,null)}function pe(t,i,o){let c=i.isWebGLCubeRenderTarget===!0;if(n.bindFramebuffer(e.FRAMEBUFFER,t),!(i.depthTexture&&i.depthTexture.isDepthTexture))throw Error(`THREE.WebGLTextures: renderTarget.depthTexture must be an instance of THREE.DepthTexture.`);let l=r.get(i.depthTexture);if(l.__renderTarget=i,(!l.__webglTexture||i.depthTexture.image.width!==i.width||i.depthTexture.image.height!==i.height)&&(i.depthTexture.image.width=i.width,i.depthTexture.image.height=i.height,i.depthTexture.needsUpdate=!0),c){if(l.__webglInit===void 0&&(l.__webglInit=!0,i.depthTexture.addEventListener(`dispose`,C)),l.__webglTexture===void 0){l.__webglTexture=e.createTexture(),n.bindTexture(e.TEXTURE_CUBE_MAP,l.__webglTexture),F(e.TEXTURE_CUBE_MAP,i.depthTexture);let t=a.convert(i.depthTexture.format),r=a.convert(i.depthTexture.type),o;i.depthTexture.format===1026?o=e.DEPTH_COMPONENT24:i.depthTexture.format===1027&&(o=e.DEPTH24_STENCIL8);for(let n=0;n<6;n++)e.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+n,0,o,i.width,i.height,0,t,r,null)}}else P(i.depthTexture,0);let u=l.__webglTexture,d=be(i),f=c?e.TEXTURE_CUBE_MAP_POSITIVE_X+o:e.TEXTURE_2D,p=i.depthTexture.format===1027?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;if(i.depthTexture.format===1026)L(i)?s.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,p,f,u,0,d):e.framebufferTexture2D(e.FRAMEBUFFER,p,f,u,0);else if(i.depthTexture.format===1027)L(i)?s.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,p,f,u,0,d):e.framebufferTexture2D(e.FRAMEBUFFER,p,f,u,0);else throw Error(`THREE.WebGLTextures: Unknown depthTexture format.`)}function I(t){let i=r.get(t),a=t.isWebGLCubeRenderTarget===!0;if(i.__boundDepthTexture!==t.depthTexture){let e=t.depthTexture;if(i.__depthDisposeCallback&&i.__depthDisposeCallback(),e){let t=()=>{delete i.__boundDepthTexture,delete i.__depthDisposeCallback,e.removeEventListener(`dispose`,t)};e.addEventListener(`dispose`,t),i.__depthDisposeCallback=t}i.__boundDepthTexture=e}if(t.depthTexture&&!i.__autoAllocateDepthBuffer)if(a)for(let e=0;e<6;e++)pe(i.__webglFramebuffer[e],t,e);else{let e=t.texture.mipmaps;e&&e.length>0?pe(i.__webglFramebuffer[0],t,0):pe(i.__webglFramebuffer,t,0)}else if(a){i.__webglDepthbuffer=[];for(let r=0;r<6;r++)if(n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer[r]),i.__webglDepthbuffer[r]===void 0)i.__webglDepthbuffer[r]=e.createRenderbuffer(),fe(i.__webglDepthbuffer[r],t,!1);else{let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,a=i.__webglDepthbuffer[r];e.bindRenderbuffer(e.RENDERBUFFER,a),e.framebufferRenderbuffer(e.FRAMEBUFFER,n,e.RENDERBUFFER,a)}}else{let r=t.texture.mipmaps;if(r&&r.length>0?n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer[0]):n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer),i.__webglDepthbuffer===void 0)i.__webglDepthbuffer=e.createRenderbuffer(),fe(i.__webglDepthbuffer,t,!1);else{let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,r=i.__webglDepthbuffer;e.bindRenderbuffer(e.RENDERBUFFER,r),e.framebufferRenderbuffer(e.FRAMEBUFFER,n,e.RENDERBUFFER,r)}}n.bindFramebuffer(e.FRAMEBUFFER,null)}function me(t,n,i){let a=r.get(t);n!==void 0&&de(a.__webglFramebuffer,t,t.texture,e.COLOR_ATTACHMENT0,e.TEXTURE_2D,0),i!==void 0&&I(t)}function he(t){let i=t.texture,s=r.get(t),c=r.get(i);t.addEventListener(`dispose`,w);let l=t.textures,u=t.isWebGLCubeRenderTarget===!0,d=l.length>1;if(d||(c.__webglTexture===void 0&&(c.__webglTexture=e.createTexture()),c.__version=i.version,o.memory.textures++),u){s.__webglFramebuffer=[];for(let t=0;t<6;t++)if(i.mipmaps&&i.mipmaps.length>0){s.__webglFramebuffer[t]=[];for(let n=0;n<i.mipmaps.length;n++)s.__webglFramebuffer[t][n]=e.createFramebuffer()}else s.__webglFramebuffer[t]=e.createFramebuffer()}else{if(i.mipmaps&&i.mipmaps.length>0){s.__webglFramebuffer=[];for(let t=0;t<i.mipmaps.length;t++)s.__webglFramebuffer[t]=e.createFramebuffer()}else s.__webglFramebuffer=e.createFramebuffer();if(d)for(let t=0,n=l.length;t<n;t++){let n=r.get(l[t]);n.__webglTexture===void 0&&(n.__webglTexture=e.createTexture(),o.memory.textures++)}if(t.samples>0&&L(t)===!1){s.__webglMultisampledFramebuffer=e.createFramebuffer(),s.__webglColorRenderbuffer=[],n.bindFramebuffer(e.FRAMEBUFFER,s.__webglMultisampledFramebuffer);for(let n=0;n<l.length;n++){let r=l[n];s.__webglColorRenderbuffer[n]=e.createRenderbuffer(),e.bindRenderbuffer(e.RENDERBUFFER,s.__webglColorRenderbuffer[n]);let i=a.convert(r.format,r.colorSpace),o=a.convert(r.type),c=b(r.internalFormat,i,o,r.normalized,r.colorSpace,t.isXRRenderTarget===!0),u=be(t);e.renderbufferStorageMultisample(e.RENDERBUFFER,u,c,t.width,t.height),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+n,e.RENDERBUFFER,s.__webglColorRenderbuffer[n])}e.bindRenderbuffer(e.RENDERBUFFER,null),t.depthBuffer&&(s.__webglDepthRenderbuffer=e.createRenderbuffer(),fe(s.__webglDepthRenderbuffer,t,!0)),n.bindFramebuffer(e.FRAMEBUFFER,null)}}if(u){n.bindTexture(e.TEXTURE_CUBE_MAP,c.__webglTexture),F(e.TEXTURE_CUBE_MAP,i);for(let n=0;n<6;n++)if(i.mipmaps&&i.mipmaps.length>0)for(let r=0;r<i.mipmaps.length;r++)de(s.__webglFramebuffer[n][r],t,i,e.COLOR_ATTACHMENT0,e.TEXTURE_CUBE_MAP_POSITIVE_X+n,r);else de(s.__webglFramebuffer[n],t,i,e.COLOR_ATTACHMENT0,e.TEXTURE_CUBE_MAP_POSITIVE_X+n,0);_(i)&&v(e.TEXTURE_CUBE_MAP),n.unbindTexture()}else if(d){for(let i=0,a=l.length;i<a;i++){let a=l[i],o=r.get(a),c=e.TEXTURE_2D;(t.isWebGL3DRenderTarget||t.isWebGLArrayRenderTarget)&&(c=t.isWebGL3DRenderTarget?e.TEXTURE_3D:e.TEXTURE_2D_ARRAY),n.bindTexture(c,o.__webglTexture),F(c,a),de(s.__webglFramebuffer,t,a,e.COLOR_ATTACHMENT0+i,c,0),_(a)&&v(c)}n.unbindTexture()}else{let r=e.TEXTURE_2D;if((t.isWebGL3DRenderTarget||t.isWebGLArrayRenderTarget)&&(r=t.isWebGL3DRenderTarget?e.TEXTURE_3D:e.TEXTURE_2D_ARRAY),n.bindTexture(r,c.__webglTexture),F(r,i),i.mipmaps&&i.mipmaps.length>0)for(let n=0;n<i.mipmaps.length;n++)de(s.__webglFramebuffer[n],t,i,e.COLOR_ATTACHMENT0,r,n);else de(s.__webglFramebuffer,t,i,e.COLOR_ATTACHMENT0,r,0);_(i)&&v(r),n.unbindTexture()}t.depthBuffer&&I(t)}function ge(e){let t=e.textures;for(let i=0,a=t.length;i<a;i++){let a=t[i];if(_(a)){let t=y(e),i=r.get(a).__webglTexture;n.bindTexture(t,i),v(t),n.unbindTexture()}}}let _e=[],ve=[];function ye(t){if(t.samples>0){if(L(t)===!1){let i=t.textures,a=t.width,o=t.height,s=e.COLOR_BUFFER_BIT,l=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,u=r.get(t),d=i.length>1;if(d)for(let t=0;t<i.length;t++)n.bindFramebuffer(e.FRAMEBUFFER,u.__webglMultisampledFramebuffer),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.RENDERBUFFER,null),n.bindFramebuffer(e.FRAMEBUFFER,u.__webglFramebuffer),e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.TEXTURE_2D,null,0);n.bindFramebuffer(e.READ_FRAMEBUFFER,u.__webglMultisampledFramebuffer);let f=t.texture.mipmaps;f&&f.length>0?n.bindFramebuffer(e.DRAW_FRAMEBUFFER,u.__webglFramebuffer[0]):n.bindFramebuffer(e.DRAW_FRAMEBUFFER,u.__webglFramebuffer);for(let n=0;n<i.length;n++){if(t.resolveDepthBuffer&&(t.depthBuffer&&(s|=e.DEPTH_BUFFER_BIT),t.stencilBuffer&&t.resolveStencilBuffer&&(s|=e.STENCIL_BUFFER_BIT)),d){e.framebufferRenderbuffer(e.READ_FRAMEBUFFER,e.COLOR_ATTACHMENT0,e.RENDERBUFFER,u.__webglColorRenderbuffer[n]);let t=r.get(i[n]).__webglTexture;e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0,e.TEXTURE_2D,t,0)}e.blitFramebuffer(0,0,a,o,0,0,a,o,s,e.NEAREST),c===!0&&(_e.length=0,ve.length=0,_e.push(e.COLOR_ATTACHMENT0+n),t.depthBuffer&&t.resolveDepthBuffer===!1&&(_e.push(l),ve.push(l),e.invalidateFramebuffer(e.DRAW_FRAMEBUFFER,ve)),e.invalidateFramebuffer(e.READ_FRAMEBUFFER,_e))}if(n.bindFramebuffer(e.READ_FRAMEBUFFER,null),n.bindFramebuffer(e.DRAW_FRAMEBUFFER,null),d)for(let t=0;t<i.length;t++){n.bindFramebuffer(e.FRAMEBUFFER,u.__webglMultisampledFramebuffer),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.RENDERBUFFER,u.__webglColorRenderbuffer[t]);let a=r.get(i[t]).__webglTexture;n.bindFramebuffer(e.FRAMEBUFFER,u.__webglFramebuffer),e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.TEXTURE_2D,a,0)}n.bindFramebuffer(e.DRAW_FRAMEBUFFER,u.__webglMultisampledFramebuffer)}else if(t.depthBuffer&&t.resolveDepthBuffer===!1&&c){let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;e.invalidateFramebuffer(e.DRAW_FRAMEBUFFER,[n])}}}function be(e){return Math.min(i.maxSamples,e.samples)}function L(e){let n=r.get(e);return e.samples>0&&t.has(`WEBGL_multisampled_render_to_texture`)===!0&&n.__useRenderToTexture!==!1}function xe(e){let t=o.render.frame;u.get(e)!==t&&(u.set(e,t),e.update())}function Se(e,t){let n=e.colorSpace,r=e.format,i=e.type;return e.isCompressedTexture===!0||e.isVideoTexture===!0||n!==`srgb-linear`&&n!==``&&(Sp.getTransfer(n)===`srgb`?(r!==1023||i!==1009)&&Y(`WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType.`):X(`WebGLTextures: Unsupported texture color space:`,n)),t}function Ce(e){return typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement?(l.width=e.naturalWidth||e.width,l.height=e.naturalHeight||e.height):typeof VideoFrame<`u`&&e instanceof VideoFrame?(l.width=e.displayWidth,l.height=e.displayHeight):(l.width=e.width,l.height=e.height),l}this.allocateTextureUnit=M,this.resetTextureUnits=k,this.getTextureUnits=A,this.setTextureUnits=j,this.setTexture2D=P,this.setTexture2DArray=ee,this.setTexture3D=te,this.setTextureCube=ne,this.rebindTextures=me,this.setupRenderTarget=he,this.updateRenderTargetMipmap=ge,this.updateMultisampleRenderTarget=ye,this.setupDepthRenderbuffer=I,this.setupFrameBufferTexture=de,this.useMultisampledRTT=L,this.isReversedDepthBuffer=function(){return n.buffers.depth.getReversed()}}function kb(e,t){function n(n,r=``){let i,a=Sp.getTransfer(r);if(n===1009)return e.UNSIGNED_BYTE;if(n===1017)return e.UNSIGNED_SHORT_4_4_4_4;if(n===1018)return e.UNSIGNED_SHORT_5_5_5_1;if(n===35902)return e.UNSIGNED_INT_5_9_9_9_REV;if(n===35899)return e.UNSIGNED_INT_10F_11F_11F_REV;if(n===1010)return e.BYTE;if(n===1011)return e.SHORT;if(n===1012)return e.UNSIGNED_SHORT;if(n===1013)return e.INT;if(n===1014)return e.UNSIGNED_INT;if(n===1015)return e.FLOAT;if(n===1016)return e.HALF_FLOAT;if(n===1021)return e.ALPHA;if(n===1022)return e.RGB;if(n===1023)return e.RGBA;if(n===1026)return e.DEPTH_COMPONENT;if(n===1027)return e.DEPTH_STENCIL;if(n===1028)return e.RED;if(n===1029)return e.RED_INTEGER;if(n===1030)return e.RG;if(n===1031)return e.RG_INTEGER;if(n===1033)return e.RGBA_INTEGER;if(n===33776||n===33777||n===33778||n===33779)if(a===`srgb`)if(i=t.get(`WEBGL_compressed_texture_s3tc_srgb`),i!==null){if(n===33776)return i.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(n===33777)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(n===33778)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(n===33779)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(i=t.get(`WEBGL_compressed_texture_s3tc`),i!==null){if(n===33776)return i.COMPRESSED_RGB_S3TC_DXT1_EXT;if(n===33777)return i.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(n===33778)return i.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(n===33779)return i.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(n===35840||n===35841||n===35842||n===35843)if(i=t.get(`WEBGL_compressed_texture_pvrtc`),i!==null){if(n===35840)return i.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(n===35841)return i.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(n===35842)return i.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(n===35843)return i.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(n===36196||n===37492||n===37496||n===37488||n===37489||n===37490||n===37491)if(i=t.get(`WEBGL_compressed_texture_etc`),i!==null){if(n===36196||n===37492)return a===`srgb`?i.COMPRESSED_SRGB8_ETC2:i.COMPRESSED_RGB8_ETC2;if(n===37496)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:i.COMPRESSED_RGBA8_ETC2_EAC;if(n===37488)return i.COMPRESSED_R11_EAC;if(n===37489)return i.COMPRESSED_SIGNED_R11_EAC;if(n===37490)return i.COMPRESSED_RG11_EAC;if(n===37491)return i.COMPRESSED_SIGNED_RG11_EAC}else return null;if(n===37808||n===37809||n===37810||n===37811||n===37812||n===37813||n===37814||n===37815||n===37816||n===37817||n===37818||n===37819||n===37820||n===37821)if(i=t.get(`WEBGL_compressed_texture_astc`),i!==null){if(n===37808)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:i.COMPRESSED_RGBA_ASTC_4x4_KHR;if(n===37809)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:i.COMPRESSED_RGBA_ASTC_5x4_KHR;if(n===37810)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:i.COMPRESSED_RGBA_ASTC_5x5_KHR;if(n===37811)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:i.COMPRESSED_RGBA_ASTC_6x5_KHR;if(n===37812)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:i.COMPRESSED_RGBA_ASTC_6x6_KHR;if(n===37813)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:i.COMPRESSED_RGBA_ASTC_8x5_KHR;if(n===37814)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:i.COMPRESSED_RGBA_ASTC_8x6_KHR;if(n===37815)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:i.COMPRESSED_RGBA_ASTC_8x8_KHR;if(n===37816)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:i.COMPRESSED_RGBA_ASTC_10x5_KHR;if(n===37817)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:i.COMPRESSED_RGBA_ASTC_10x6_KHR;if(n===37818)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:i.COMPRESSED_RGBA_ASTC_10x8_KHR;if(n===37819)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:i.COMPRESSED_RGBA_ASTC_10x10_KHR;if(n===37820)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:i.COMPRESSED_RGBA_ASTC_12x10_KHR;if(n===37821)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:i.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(n===36492||n===36494||n===36495)if(i=t.get(`EXT_texture_compression_bptc`),i!==null){if(n===36492)return a===`srgb`?i.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:i.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(n===36494)return i.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(n===36495)return i.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(n===36283||n===36284||n===36285||n===36286)if(i=t.get(`EXT_texture_compression_rgtc`),i!==null){if(n===36283)return i.COMPRESSED_RED_RGTC1_EXT;if(n===36284)return i.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(n===36285)return i.COMPRESSED_RED_GREEN_RGTC2_EXT;if(n===36286)return i.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return n===1020?e.UNSIGNED_INT_24_8:e[n]===void 0?null:e[n]}return{convert:n}}var Ab=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,jb=`
uniform sampler2DArray depthColor;
uniform float depthWidth;
uniform float depthHeight;

void main() {

	vec2 coord = vec2( gl_FragCoord.x / depthWidth, gl_FragCoord.y / depthHeight );

	if ( coord.x >= 1.0 ) {

		gl_FragDepth = texture( depthColor, vec3( coord.x - 1.0, coord.y, 1 ) ).r;

	} else {

		gl_FragDepth = texture( depthColor, vec3( coord.x, coord.y, 0 ) ).r;

	}

}`,Mb=class{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(e,t){if(this.texture===null){let n=new fg(e.texture);(e.depthNear!==t.depthNear||e.depthFar!==t.depthFar)&&(this.depthNear=e.depthNear,this.depthFar=e.depthFar),this.texture=n}}getMesh(e){if(this.texture!==null&&this.mesh===null){let t=e.cameras[0].viewport,n=new Cg({vertexShader:Ab,fragmentShader:jb,uniforms:{depthColor:{value:this.texture},depthWidth:{value:t.z},depthHeight:{value:t.w}}});this.mesh=new Rh(new mg(20,20),n)}return this.mesh}reset(){this.texture=null,this.mesh=null}getDepthTexture(){return this.texture}},Nb=class extends ip{constructor(e,t){super();let n=this,r=null,i=1,a=null,o=`local-floor`,s=1,c=null,l=null,u=null,d=null,f=null,p=null,m=typeof XRWebGLBinding<`u`,h=new Mb,g={},_=t.getContextAttributes(),v=null,y=null,b=[],x=[],S=new mp,C=null,w=new n_;w.viewport=new Np;let T=new n_;T.viewport=new Np;let E=[w,T],D=new u_,O=null,k=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(e){let t=b[e];return t===void 0&&(t=new mm,b[e]=t),t.getTargetRaySpace()},this.getControllerGrip=function(e){let t=b[e];return t===void 0&&(t=new mm,b[e]=t),t.getGripSpace()},this.getHand=function(e){let t=b[e];return t===void 0&&(t=new mm,b[e]=t),t.getHandSpace()};function A(e){let t=x.indexOf(e.inputSource);if(t===-1)return;let n=b[t];n!==void 0&&(n.update(e.inputSource,e.frame,c||a),n.dispatchEvent({type:e.type,data:e.inputSource}))}function j(){r.removeEventListener(`select`,A),r.removeEventListener(`selectstart`,A),r.removeEventListener(`selectend`,A),r.removeEventListener(`squeeze`,A),r.removeEventListener(`squeezestart`,A),r.removeEventListener(`squeezeend`,A),r.removeEventListener(`end`,j),r.removeEventListener(`inputsourceschange`,M);for(let e=0;e<b.length;e++){let t=x[e];t!==null&&(x[e]=null,b[e].disconnect(t))}O=null,k=null,h.reset();for(let e in g)delete g[e];e.setRenderTarget(v),f=null,d=null,u=null,r=null,y=null,ae.stop(),n.isPresenting=!1,e.setPixelRatio(C),e.setSize(S.width,S.height,!1),n.dispatchEvent({type:`sessionend`})}this.setFramebufferScaleFactor=function(e){i=e,n.isPresenting===!0&&Y(`WebXRManager: Cannot change framebuffer scale while presenting.`)},this.setReferenceSpaceType=function(e){o=e,n.isPresenting===!0&&Y(`WebXRManager: Cannot change reference space type while presenting.`)},this.getReferenceSpace=function(){return c||a},this.setReferenceSpace=function(e){c=e},this.getBaseLayer=function(){return d===null?f:d},this.getBinding=function(){return u===null&&m&&(u=new XRWebGLBinding(r,t)),u},this.getFrame=function(){return p},this.getSession=function(){return r},this.setSession=async function(l){if(r=l,r!==null){if(v=e.getRenderTarget(),r.addEventListener(`select`,A),r.addEventListener(`selectstart`,A),r.addEventListener(`selectend`,A),r.addEventListener(`squeeze`,A),r.addEventListener(`squeezestart`,A),r.addEventListener(`squeezeend`,A),r.addEventListener(`end`,j),r.addEventListener(`inputsourceschange`,M),_.xrCompatible!==!0&&await t.makeXRCompatible(),C=e.getPixelRatio(),e.getSize(S),m&&`createProjectionLayer`in XRWebGLBinding.prototype){let n=null,a=null,o=null;_.depth&&(o=_.stencil?t.DEPTH24_STENCIL8:t.DEPTH_COMPONENT24,n=_.stencil?Ud:Hd,a=_.stencil?Id:jd);let s={colorFormat:t.RGBA8,depthFormat:o,scaleFactor:i};u=this.getBinding(),d=u.createProjectionLayer(s),r.updateRenderState({layers:[d]}),e.setPixelRatio(1),e.setSize(d.textureWidth,d.textureHeight,!1),y=new Fp(d.textureWidth,d.textureHeight,{format:Vd,type:Ed,depthTexture:new ug(d.textureWidth,d.textureHeight,a,void 0,void 0,void 0,void 0,void 0,void 0,n),stencilBuffer:_.stencil,colorSpace:e.outputColorSpace,samples:_.antialias?4:0,resolveDepthBuffer:d.ignoreDepthValues===!1,resolveStencilBuffer:d.ignoreDepthValues===!1})}else{let n={antialias:_.antialias,alpha:!0,depth:_.depth,stencil:_.stencil,framebufferScaleFactor:i};f=new XRWebGLLayer(r,t,n),r.updateRenderState({baseLayer:f}),e.setPixelRatio(1),e.setSize(f.framebufferWidth,f.framebufferHeight,!1),y=new Fp(f.framebufferWidth,f.framebufferHeight,{format:Vd,type:Ed,colorSpace:e.outputColorSpace,stencilBuffer:_.stencil,resolveDepthBuffer:f.ignoreDepthValues===!1,resolveStencilBuffer:f.ignoreDepthValues===!1})}y.isXRRenderTarget=!0,this.setFoveation(s),c=null,a=await r.requestReferenceSpace(o),ae.setContext(r),ae.start(),n.isPresenting=!0,n.dispatchEvent({type:`sessionstart`})}},this.getEnvironmentBlendMode=function(){if(r!==null)return r.environmentBlendMode},this.getDepthTexture=function(){return h.getDepthTexture()};function M(e){for(let t=0;t<e.removed.length;t++){let n=e.removed[t],r=x.indexOf(n);r>=0&&(x[r]=null,b[r].disconnect(n))}for(let t=0;t<e.added.length;t++){let n=e.added[t],r=x.indexOf(n);if(r===-1){for(let e=0;e<b.length;e++)if(e>=x.length){x.push(n),r=e;break}else if(x[e]===null){x[e]=n,r=e;break}if(r===-1)break}let i=b[r];i&&i.connect(n)}}let N=new Z,P=new Z;function ee(e,t,n){N.setFromMatrixPosition(t.matrixWorld),P.setFromMatrixPosition(n.matrixWorld);let r=N.distanceTo(P),i=t.projectionMatrix.elements,a=n.projectionMatrix.elements,o=i[14]/(i[10]-1),s=i[14]/(i[10]+1),c=(i[9]+1)/i[5],l=(i[9]-1)/i[5],u=(i[8]-1)/i[0],d=(a[8]+1)/a[0],f=o*u,p=o*d,m=r/(-u+d),h=m*-u;if(t.matrixWorld.decompose(e.position,e.quaternion,e.scale),e.translateX(h),e.translateZ(m),e.matrixWorld.compose(e.position,e.quaternion,e.scale),e.matrixWorldInverse.copy(e.matrixWorld).invert(),i[10]===-1)e.projectionMatrix.copy(t.projectionMatrix),e.projectionMatrixInverse.copy(t.projectionMatrixInverse);else{let t=o+m,n=s+m,i=f-h,a=p+(r-h),u=c*s/n*t,d=l*s/n*t;e.projectionMatrix.makePerspective(i,a,u,d,t,n),e.projectionMatrixInverse.copy(e.projectionMatrix).invert()}}function te(e,t){t===null?e.matrixWorld.copy(e.matrix):e.matrixWorld.multiplyMatrices(t.matrixWorld,e.matrix),e.matrixWorldInverse.copy(e.matrixWorld).invert()}this.updateCamera=function(e){if(r===null)return;let t=e.near,n=e.far;h.texture!==null&&(h.depthNear>0&&(t=h.depthNear),h.depthFar>0&&(n=h.depthFar)),D.near=T.near=w.near=t,D.far=T.far=w.far=n,(O!==D.near||k!==D.far)&&(r.updateRenderState({depthNear:D.near,depthFar:D.far}),O=D.near,k=D.far),D.layers.mask=e.layers.mask|6,w.layers.mask=D.layers.mask&-5,T.layers.mask=D.layers.mask&-3;let i=e.parent,a=D.cameras;te(D,i);for(let e=0;e<a.length;e++)te(a[e],i);a.length===2?ee(D,w,T):D.projectionMatrix.copy(w.projectionMatrix),ne(e,D,i)};function ne(e,t,n){n===null?e.matrix.copy(t.matrixWorld):(e.matrix.copy(n.matrixWorld),e.matrix.invert(),e.matrix.multiply(t.matrixWorld)),e.matrix.decompose(e.position,e.quaternion,e.scale),e.updateMatrixWorld(!0),e.projectionMatrix.copy(t.projectionMatrix),e.projectionMatrixInverse.copy(t.projectionMatrixInverse),e.isPerspectiveCamera&&(e.fov=sp*2*Math.atan(1/e.projectionMatrix.elements[5]),e.zoom=1)}this.getCamera=function(){return D},this.getFoveation=function(){if(!(d===null&&f===null))return s},this.setFoveation=function(e){s=e,d!==null&&(d.fixedFoveation=e),f!==null&&f.fixedFoveation!==void 0&&(f.fixedFoveation=e)},this.hasDepthSensing=function(){return h.texture!==null},this.getDepthSensingMesh=function(){return h.getMesh(D)},this.getCameraTexture=function(e){return g[e]};let re=null;function ie(t,i){if(l=i.getViewerPose(c||a),p=i,l!==null){let t=l.views;f!==null&&(e.setRenderTargetFramebuffer(y,f.framebuffer),e.setRenderTarget(y));let i=!1;t.length!==D.cameras.length&&(D.cameras.length=0,i=!0);for(let n=0;n<t.length;n++){let r=t[n],a=null;if(f!==null)a=f.getViewport(r);else{let t=u.getViewSubImage(d,r);a=t.viewport,n===0&&(e.setRenderTargetTextures(y,t.colorTexture,t.depthStencilTexture),e.setRenderTarget(y))}let o=E[n];o===void 0&&(o=new n_,o.layers.enable(n),o.viewport=new Np,E[n]=o),o.matrix.fromArray(r.transform.matrix),o.matrix.decompose(o.position,o.quaternion,o.scale),o.projectionMatrix.fromArray(r.projectionMatrix),o.projectionMatrixInverse.copy(o.projectionMatrix).invert(),o.viewport.set(a.x,a.y,a.width,a.height),n===0&&(D.matrix.copy(o.matrix),D.matrix.decompose(D.position,D.quaternion,D.scale)),i===!0&&D.cameras.push(o)}let a=r.enabledFeatures;if(a&&a.includes(`depth-sensing`)&&r.depthUsage==`gpu-optimized`&&m){u=n.getBinding();let e=u.getDepthInformation(t[0]);e&&e.isValid&&e.texture&&h.init(e,r.renderState)}if(a&&a.includes(`camera-access`)&&m){e.state.unbindTexture(),u=n.getBinding();for(let e=0;e<t.length;e++){let n=t[e].camera;if(n){let e=g[n];e||(e=new fg,g[n]=e);let t=u.getCameraImage(n);e.sourceTexture=t}}}}for(let e=0;e<b.length;e++){let t=x[e],n=b[e];t!==null&&n!==void 0&&n.update(t,i,c||a)}re&&re(t,i),i.detectedPlanes&&n.dispatchEvent({type:`planesdetected`,data:i}),p=null}let ae=new T_;ae.setAnimationLoop(ie),this.setAnimationLoop=function(e){re=e},this.dispose=function(){}}},Pb=new Rp,Fb=new Q;Fb.set(-1,0,0,0,1,0,0,0,1);function Ib(e,t){function n(e,t){e.matrixAutoUpdate===!0&&e.updateMatrix(),t.value.copy(e.matrix)}function r(t,n){n.color.getRGB(t.fogColor.value,yg(e)),n.isFog?(t.fogNear.value=n.near,t.fogFar.value=n.far):n.isFogExp2&&(t.fogDensity.value=n.density)}function i(e,t,n,r,i){t.isNodeMaterial?t.uniformsNeedUpdate=!1:t.isMeshBasicMaterial?a(e,t):t.isMeshLambertMaterial?(a(e,t),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)):t.isMeshToonMaterial?(a(e,t),d(e,t)):t.isMeshPhongMaterial?(a(e,t),u(e,t),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)):t.isMeshStandardMaterial?(a(e,t),f(e,t),t.isMeshPhysicalMaterial&&p(e,t,i)):t.isMeshMatcapMaterial?(a(e,t),m(e,t)):t.isMeshDepthMaterial?a(e,t):t.isMeshDistanceMaterial?(a(e,t),h(e,t)):t.isMeshNormalMaterial?a(e,t):t.isLineBasicMaterial?(o(e,t),t.isLineDashedMaterial&&s(e,t)):t.isPointsMaterial?c(e,t,n,r):t.isSpriteMaterial?l(e,t):t.isShadowMaterial?(e.color.value.copy(t.color),e.opacity.value=t.opacity):t.isShaderMaterial&&(t.uniformsNeedUpdate=!1)}function a(e,r){e.opacity.value=r.opacity,r.color&&e.diffuse.value.copy(r.color),r.emissive&&e.emissive.value.copy(r.emissive).multiplyScalar(r.emissiveIntensity),r.map&&(e.map.value=r.map,n(r.map,e.mapTransform)),r.alphaMap&&(e.alphaMap.value=r.alphaMap,n(r.alphaMap,e.alphaMapTransform)),r.bumpMap&&(e.bumpMap.value=r.bumpMap,n(r.bumpMap,e.bumpMapTransform),e.bumpScale.value=r.bumpScale,r.side===1&&(e.bumpScale.value*=-1)),r.normalMap&&(e.normalMap.value=r.normalMap,n(r.normalMap,e.normalMapTransform),e.normalScale.value.copy(r.normalScale),r.side===1&&e.normalScale.value.negate()),r.displacementMap&&(e.displacementMap.value=r.displacementMap,n(r.displacementMap,e.displacementMapTransform),e.displacementScale.value=r.displacementScale,e.displacementBias.value=r.displacementBias),r.emissiveMap&&(e.emissiveMap.value=r.emissiveMap,n(r.emissiveMap,e.emissiveMapTransform)),r.specularMap&&(e.specularMap.value=r.specularMap,n(r.specularMap,e.specularMapTransform)),r.alphaTest>0&&(e.alphaTest.value=r.alphaTest);let i=t.get(r),a=i.envMap,o=i.envMapRotation;a&&(e.envMap.value=a,e.envMapRotation.value.setFromMatrix4(Pb.makeRotationFromEuler(o)).transpose(),a.isCubeTexture&&a.isRenderTargetTexture===!1&&e.envMapRotation.value.premultiply(Fb),e.reflectivity.value=r.reflectivity,e.ior.value=r.ior,e.refractionRatio.value=r.refractionRatio),r.lightMap&&(e.lightMap.value=r.lightMap,e.lightMapIntensity.value=r.lightMapIntensity,n(r.lightMap,e.lightMapTransform)),r.aoMap&&(e.aoMap.value=r.aoMap,e.aoMapIntensity.value=r.aoMapIntensity,n(r.aoMap,e.aoMapTransform))}function o(e,t){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,t.map&&(e.map.value=t.map,n(t.map,e.mapTransform))}function s(e,t){e.dashSize.value=t.dashSize,e.totalSize.value=t.dashSize+t.gapSize,e.scale.value=t.scale}function c(e,t,r,i){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,e.size.value=t.size*r,e.scale.value=i*.5,t.map&&(e.map.value=t.map,n(t.map,e.uvTransform)),t.alphaMap&&(e.alphaMap.value=t.alphaMap,n(t.alphaMap,e.alphaMapTransform)),t.alphaTest>0&&(e.alphaTest.value=t.alphaTest)}function l(e,t){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,e.rotation.value=t.rotation,t.map&&(e.map.value=t.map,n(t.map,e.mapTransform)),t.alphaMap&&(e.alphaMap.value=t.alphaMap,n(t.alphaMap,e.alphaMapTransform)),t.alphaTest>0&&(e.alphaTest.value=t.alphaTest)}function u(e,t){e.specular.value.copy(t.specular),e.shininess.value=Math.max(t.shininess,1e-4)}function d(e,t){t.gradientMap&&(e.gradientMap.value=t.gradientMap)}function f(e,t){e.metalness.value=t.metalness,t.metalnessMap&&(e.metalnessMap.value=t.metalnessMap,n(t.metalnessMap,e.metalnessMapTransform)),e.roughness.value=t.roughness,t.roughnessMap&&(e.roughnessMap.value=t.roughnessMap,n(t.roughnessMap,e.roughnessMapTransform)),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)}function p(e,t,r){e.ior.value=t.ior,t.sheen>0&&(e.sheenColor.value.copy(t.sheenColor).multiplyScalar(t.sheen),e.sheenRoughness.value=t.sheenRoughness,t.sheenColorMap&&(e.sheenColorMap.value=t.sheenColorMap,n(t.sheenColorMap,e.sheenColorMapTransform)),t.sheenRoughnessMap&&(e.sheenRoughnessMap.value=t.sheenRoughnessMap,n(t.sheenRoughnessMap,e.sheenRoughnessMapTransform))),t.clearcoat>0&&(e.clearcoat.value=t.clearcoat,e.clearcoatRoughness.value=t.clearcoatRoughness,t.clearcoatMap&&(e.clearcoatMap.value=t.clearcoatMap,n(t.clearcoatMap,e.clearcoatMapTransform)),t.clearcoatRoughnessMap&&(e.clearcoatRoughnessMap.value=t.clearcoatRoughnessMap,n(t.clearcoatRoughnessMap,e.clearcoatRoughnessMapTransform)),t.clearcoatNormalMap&&(e.clearcoatNormalMap.value=t.clearcoatNormalMap,n(t.clearcoatNormalMap,e.clearcoatNormalMapTransform),e.clearcoatNormalScale.value.copy(t.clearcoatNormalScale),t.side===1&&e.clearcoatNormalScale.value.negate())),t.dispersion>0&&(e.dispersion.value=t.dispersion),t.iridescence>0&&(e.iridescence.value=t.iridescence,e.iridescenceIOR.value=t.iridescenceIOR,e.iridescenceThicknessMinimum.value=t.iridescenceThicknessRange[0],e.iridescenceThicknessMaximum.value=t.iridescenceThicknessRange[1],t.iridescenceMap&&(e.iridescenceMap.value=t.iridescenceMap,n(t.iridescenceMap,e.iridescenceMapTransform)),t.iridescenceThicknessMap&&(e.iridescenceThicknessMap.value=t.iridescenceThicknessMap,n(t.iridescenceThicknessMap,e.iridescenceThicknessMapTransform))),t.transmission>0&&(e.transmission.value=t.transmission,e.transmissionSamplerMap.value=r.texture,e.transmissionSamplerSize.value.set(r.width,r.height),t.transmissionMap&&(e.transmissionMap.value=t.transmissionMap,n(t.transmissionMap,e.transmissionMapTransform)),e.thickness.value=t.thickness,t.thicknessMap&&(e.thicknessMap.value=t.thicknessMap,n(t.thicknessMap,e.thicknessMapTransform)),e.attenuationDistance.value=t.attenuationDistance,e.attenuationColor.value.copy(t.attenuationColor)),t.anisotropy>0&&(e.anisotropyVector.value.set(t.anisotropy*Math.cos(t.anisotropyRotation),t.anisotropy*Math.sin(t.anisotropyRotation)),t.anisotropyMap&&(e.anisotropyMap.value=t.anisotropyMap,n(t.anisotropyMap,e.anisotropyMapTransform))),e.specularIntensity.value=t.specularIntensity,e.specularColor.value.copy(t.specularColor),t.specularColorMap&&(e.specularColorMap.value=t.specularColorMap,n(t.specularColorMap,e.specularColorMapTransform)),t.specularIntensityMap&&(e.specularIntensityMap.value=t.specularIntensityMap,n(t.specularIntensityMap,e.specularIntensityMapTransform))}function m(e,t){t.matcap&&(e.matcap.value=t.matcap)}function h(e,n){let r=t.get(n).light;e.referencePosition.value.setFromMatrixPosition(r.matrixWorld),e.nearDistance.value=r.shadow.camera.near,e.farDistance.value=r.shadow.camera.far}return{refreshFogUniforms:r,refreshMaterialUniforms:i}}function Lb(e,t,n,r){let i={},a={},o=[],s=e.getParameter(e.MAX_UNIFORM_BUFFER_BINDINGS);function c(e,t){let n=t.program;r.uniformBlockBinding(e,n)}function l(e,n){let o=i[e.id];o===void 0&&(g(e),o=u(e),i[e.id]=o,e.addEventListener(`dispose`,v));let s=n.program;r.updateUBOMapping(e,s);let c=t.render.frame;a[e.id]!==c&&(f(e),a[e.id]=c)}function u(t){let n=d();t.__bindingPointIndex=n;let r=e.createBuffer(),i=t.__size,a=t.usage;return e.bindBuffer(e.UNIFORM_BUFFER,r),e.bufferData(e.UNIFORM_BUFFER,i,a),e.bindBuffer(e.UNIFORM_BUFFER,null),e.bindBufferBase(e.UNIFORM_BUFFER,n,r),r}function d(){for(let e=0;e<s;e++)if(o.indexOf(e)===-1)return o.push(e),e;return X(`WebGLRenderer: Maximum number of simultaneously usable uniforms groups reached.`),0}function f(t){let n=i[t.id],r=t.uniforms,a=t.__cache;e.bindBuffer(e.UNIFORM_BUFFER,n);for(let e=0,t=r.length;e<t;e++){let t=r[e];if(Array.isArray(t))for(let n=0,r=t.length;n<r;n++)p(t[n],e,n,a);else p(t,e,0,a)}e.bindBuffer(e.UNIFORM_BUFFER,null)}function p(t,n,r,i){if(h(t,n,r,i)===!0){let n=t.__offset,r=t.value;if(Array.isArray(r)){let e=0;for(let n=0;n<r.length;n++){let i=r[n],a=_(i);m(i,t.__data,e),typeof i!=`number`&&typeof i!=`boolean`&&!i.isMatrix3&&!ArrayBuffer.isView(i)&&(e+=a.storage/Float32Array.BYTES_PER_ELEMENT)}}else m(r,t.__data,0);e.bufferSubData(e.UNIFORM_BUFFER,n,t.__data)}}function m(e,t,n){typeof e==`number`||typeof e==`boolean`?t[0]=e:e.isMatrix3?(t[0]=e.elements[0],t[1]=e.elements[1],t[2]=e.elements[2],t[3]=0,t[4]=e.elements[3],t[5]=e.elements[4],t[6]=e.elements[5],t[7]=0,t[8]=e.elements[6],t[9]=e.elements[7],t[10]=e.elements[8],t[11]=0):ArrayBuffer.isView(e)?t.set(new e.constructor(e.buffer,e.byteOffset,t.length)):e.toArray(t,n)}function h(e,t,n,r){let i=e.value,a=t+`_`+n;if(r[a]===void 0)return typeof i==`number`||typeof i==`boolean`?r[a]=i:ArrayBuffer.isView(i)?r[a]=i.slice():r[a]=i.clone(),!0;{let e=r[a];if(typeof i==`number`||typeof i==`boolean`){if(e!==i)return r[a]=i,!0}else if(ArrayBuffer.isView(i))return!0;else if(e.equals(i)===!1)return e.copy(i),!0}return!1}function g(e){let t=e.uniforms,n=0;for(let e=0,r=t.length;e<r;e++){let r=Array.isArray(t[e])?t[e]:[t[e]];for(let e=0,t=r.length;e<t;e++){let t=r[e],i=Array.isArray(t.value)?t.value:[t.value];for(let e=0,r=i.length;e<r;e++){let r=i[e],a=_(r),o=n%16,s=o%a.boundary,c=o+s;n+=s,c!==0&&16-c<a.storage&&(n+=16-c),t.__data=new Float32Array(a.storage/Float32Array.BYTES_PER_ELEMENT),t.__offset=n,n+=a.storage}}}let r=n%16;return r>0&&(n+=16-r),e.__size=n,e.__cache={},this}function _(e){let t={boundary:0,storage:0};return typeof e==`number`||typeof e==`boolean`?(t.boundary=4,t.storage=4):e.isVector2?(t.boundary=8,t.storage=8):e.isVector3||e.isColor?(t.boundary=16,t.storage=12):e.isVector4?(t.boundary=16,t.storage=16):e.isMatrix3?(t.boundary=48,t.storage=48):e.isMatrix4?(t.boundary=64,t.storage=64):e.isTexture?Y(`WebGLRenderer: Texture samplers can not be part of an uniforms group.`):ArrayBuffer.isView(e)?(t.boundary=16,t.storage=e.byteLength):Y(`WebGLRenderer: Unsupported uniform value type.`,e),t}function v(t){let n=t.target;n.removeEventListener(`dispose`,v);let r=o.indexOf(n.__bindingPointIndex);o.splice(r,1),e.deleteBuffer(i[n.id]),delete i[n.id],delete a[n.id]}function y(){for(let t in i)e.deleteBuffer(i[t]);o=[],i={},a={}}return{bind:c,update:l,dispose:y}}var Rb=new Uint16Array([12469,15057,12620,14925,13266,14620,13807,14376,14323,13990,14545,13625,14713,13328,14840,12882,14931,12528,14996,12233,15039,11829,15066,11525,15080,11295,15085,10976,15082,10705,15073,10495,13880,14564,13898,14542,13977,14430,14158,14124,14393,13732,14556,13410,14702,12996,14814,12596,14891,12291,14937,11834,14957,11489,14958,11194,14943,10803,14921,10506,14893,10278,14858,9960,14484,14039,14487,14025,14499,13941,14524,13740,14574,13468,14654,13106,14743,12678,14818,12344,14867,11893,14889,11509,14893,11180,14881,10751,14852,10428,14812,10128,14765,9754,14712,9466,14764,13480,14764,13475,14766,13440,14766,13347,14769,13070,14786,12713,14816,12387,14844,11957,14860,11549,14868,11215,14855,10751,14825,10403,14782,10044,14729,9651,14666,9352,14599,9029,14967,12835,14966,12831,14963,12804,14954,12723,14936,12564,14917,12347,14900,11958,14886,11569,14878,11247,14859,10765,14828,10401,14784,10011,14727,9600,14660,9289,14586,8893,14508,8533,15111,12234,15110,12234,15104,12216,15092,12156,15067,12010,15028,11776,14981,11500,14942,11205,14902,10752,14861,10393,14812,9991,14752,9570,14682,9252,14603,8808,14519,8445,14431,8145,15209,11449,15208,11451,15202,11451,15190,11438,15163,11384,15117,11274,15055,10979,14994,10648,14932,10343,14871,9936,14803,9532,14729,9218,14645,8742,14556,8381,14461,8020,14365,7603,15273,10603,15272,10607,15267,10619,15256,10631,15231,10614,15182,10535,15118,10389,15042,10167,14963,9787,14883,9447,14800,9115,14710,8665,14615,8318,14514,7911,14411,7507,14279,7198,15314,9675,15313,9683,15309,9712,15298,9759,15277,9797,15229,9773,15166,9668,15084,9487,14995,9274,14898,8910,14800,8539,14697,8234,14590,7790,14479,7409,14367,7067,14178,6621,15337,8619,15337,8631,15333,8677,15325,8769,15305,8871,15264,8940,15202,8909,15119,8775,15022,8565,14916,8328,14804,8009,14688,7614,14569,7287,14448,6888,14321,6483,14088,6171,15350,7402,15350,7419,15347,7480,15340,7613,15322,7804,15287,7973,15229,8057,15148,8012,15046,7846,14933,7611,14810,7357,14682,7069,14552,6656,14421,6316,14251,5948,14007,5528,15356,5942,15356,5977,15353,6119,15348,6294,15332,6551,15302,6824,15249,7044,15171,7122,15070,7050,14949,6861,14818,6611,14679,6349,14538,6067,14398,5651,14189,5311,13935,4958,15359,4123,15359,4153,15356,4296,15353,4646,15338,5160,15311,5508,15263,5829,15188,6042,15088,6094,14966,6001,14826,5796,14678,5543,14527,5287,14377,4985,14133,4586,13869,4257,15360,1563,15360,1642,15358,2076,15354,2636,15341,3350,15317,4019,15273,4429,15203,4732,15105,4911,14981,4932,14836,4818,14679,4621,14517,4386,14359,4156,14083,3795,13808,3437,15360,122,15360,137,15358,285,15355,636,15344,1274,15322,2177,15281,2765,15215,3223,15120,3451,14995,3569,14846,3567,14681,3466,14511,3305,14344,3121,14037,2800,13753,2467,15360,0,15360,1,15359,21,15355,89,15346,253,15325,479,15287,796,15225,1148,15133,1492,15008,1749,14856,1882,14685,1886,14506,1783,14324,1608,13996,1398,13702,1183]),zb=null;function Bb(){return zb===null&&(zb=new Vh(Rb,16,16,Kd,Nd),zb.name=`DFG_LUT`,zb.minFilter=Cd,zb.magFilter=Cd,zb.wrapS=vd,zb.wrapT=vd,zb.generateMipmaps=!1,zb.needsUpdate=!0),zb}var Vb=class{constructor(e={}){let{canvas:t=Xf(),context:n=null,depth:r=!0,stencil:i=!1,alpha:a=!1,antialias:o=!1,premultipliedAlpha:s=!0,preserveDrawingBuffer:c=!1,powerPreference:l=`default`,failIfMajorPerformanceCaveat:u=!1,reversedDepthBuffer:d=!1,outputBufferType:f=Ed}=e;this.isWebGLRenderer=!0;let p;if(n!==null){if(typeof WebGLRenderingContext<`u`&&n instanceof WebGLRenderingContext)throw Error(`THREE.WebGLRenderer: WebGL 1 is not supported since r163.`);p=n.getContextAttributes().alpha}else p=a;let m=f,h=new Set([Jd,qd,Gd]),g=new Set([Ed,jd,kd,Id,Pd,Fd]),_=new Uint32Array(4),v=new Int32Array(4),y=new Z,b=null,x=null,S=[],C=[],w=null;this.domElement=t,this.debug={checkShaderErrors:!0,onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this.toneMapping=0,this.toneMappingExposure=1,this.transmissionResolutionScale=1;let T=this,E=!1,D=null,O=null,k=null,A=null;this._outputColorSpace=Bf;let j=0,M=0,N=null,P=-1,ee=null,te=new Np,ne=new Np,re=null,ie=new ym(0),ae=0,F=t.width,oe=t.height,se=1,ce=null,le=null,ue=new Np(0,0,F,oe),de=new Np(0,0,F,oe),fe=!1,pe=new Yh,I=!1,me=!1,he=new Rp,ge=new Z,_e=new Np,ve={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0},ye=!1;function be(){return N===null?se:1}let L=n;function xe(e,n){return t.getContext(e,n)}try{let e={alpha:!0,depth:r,stencil:i,antialias:o,premultipliedAlpha:s,preserveDrawingBuffer:c,powerPreference:l,failIfMajorPerformanceCaveat:u};if(`setAttribute`in t&&t.setAttribute(`data-engine`,`three.js r185`),t.addEventListener(`webglcontextlost`,He,!1),t.addEventListener(`webglcontextrestored`,Ue,!1),t.addEventListener(`webglcontextcreationerror`,We,!1),L===null){let t=`webgl2`;if(L=xe(t,e),L===null)throw xe(t)?Error(`THREE.WebGLRenderer: Error creating WebGL context with your selected attributes.`):Error(`THREE.WebGLRenderer: Error creating WebGL context.`)}}catch(e){throw X(`WebGLRenderer: `+e.message),e}let Se,Ce,R,we,z,Te,Ee,De,B,Oe,ke,Ae,je,V,H,Me,Ne,Pe,Fe,Ie,Le,Re,ze;function Be(){Se=new av(L),Se.init(),Le=new kb(L,Se),Ce=new F_(L,Se,e,Le),R=new Db(L,Se),Ce.reversedDepthBuffer&&d&&R.buffers.depth.setReversed(!0),O=L.createFramebuffer(),k=L.createFramebuffer(),A=L.createFramebuffer(),we=new cv(L),z=new sb,Te=new Ob(L,Se,R,z,Ce,Le,we),Ee=new iv(T),De=new E_(L),Re=new N_(L,De),B=new ov(L,De,we,Re),Oe=new uv(L,B,De,Re,we),Pe=new lv(L,Ce,Te),H=new I_(z),ke=new ob(T,Ee,Se,Ce,Re,H),Ae=new Ib(T,z),je=new db,V=new vb(Se),Ne=new M_(T,Ee,R,Oe,p,s),Me=new Eb(T,Oe,Ce),ze=new Lb(L,we,Ce,R),Fe=new P_(L,Se,we),Ie=new sv(L,Se,we),we.programs=ke.programs,T.capabilities=Ce,T.extensions=Se,T.properties=z,T.renderLists=je,T.shadowMap=Me,T.state=R,T.info=we}Be(),m!==1009&&(w=new fv(m,t.width,t.height,o,r,i));let Ve=new Nb(T,L);this.xr=Ve,this.getContext=function(){return L},this.getContextAttributes=function(){return L.getContextAttributes()},this.forceContextLoss=function(){let e=Se.get(`WEBGL_lose_context`);e&&e.loseContext()},this.forceContextRestore=function(){let e=Se.get(`WEBGL_lose_context`);e&&e.restoreContext()},this.getPixelRatio=function(){return se},this.setPixelRatio=function(e){e!==void 0&&(se=e,this.setSize(F,oe,!1))},this.getSize=function(e){return e.set(F,oe)},this.setSize=function(e,n,r=!0){if(Ve.isPresenting){Y(`WebGLRenderer: Can't change size while VR device is presenting.`);return}F=e,oe=n,t.width=Math.floor(e*se),t.height=Math.floor(n*se),r===!0&&(t.style.width=e+`px`,t.style.height=n+`px`),w!==null&&w.setSize(t.width,t.height),this.setViewport(0,0,e,n)},this.getDrawingBufferSize=function(e){return e.set(F*se,oe*se).floor()},this.setDrawingBufferSize=function(e,n,r){F=e,oe=n,se=r,t.width=Math.floor(e*r),t.height=Math.floor(n*r),this.setViewport(0,0,e,n)},this.setEffects=function(e){if(m===1009){X(`WebGLRenderer: setEffects() requires outputBufferType set to HalfFloatType or FloatType.`);return}if(e){for(let t=0;t<e.length;t++)if(e[t].isOutputPass===!0){Y(`WebGLRenderer: OutputPass is not needed in setEffects(). Tone mapping and color space conversion are applied automatically.`);break}}w.setEffects(e||[])},this.getCurrentViewport=function(e){return e.copy(te)},this.getViewport=function(e){return e.copy(ue)},this.setViewport=function(e,t,n,r){e.isVector4?ue.set(e.x,e.y,e.z,e.w):ue.set(e,t,n,r),R.viewport(te.copy(ue).multiplyScalar(se).round())},this.getScissor=function(e){return e.copy(de)},this.setScissor=function(e,t,n,r){e.isVector4?de.set(e.x,e.y,e.z,e.w):de.set(e,t,n,r),R.scissor(ne.copy(de).multiplyScalar(se).round())},this.getScissorTest=function(){return fe},this.setScissorTest=function(e){R.setScissorTest(fe=e)},this.setOpaqueSort=function(e){ce=e},this.setTransparentSort=function(e){le=e},this.getClearColor=function(e){return e.copy(Ne.getClearColor())},this.setClearColor=function(){Ne.setClearColor(...arguments)},this.getClearAlpha=function(){return Ne.getClearAlpha()},this.setClearAlpha=function(){Ne.setClearAlpha(...arguments)},this.clear=function(e=!0,t=!0,n=!0){let r=0;if(e){let e=!1;if(N!==null){let t=N.texture.format;e=h.has(t)}if(e){let e=N.texture.type,t=g.has(e),n=Ne.getClearColor(),r=Ne.getClearAlpha(),i=n.r,a=n.g,o=n.b;t?(_[0]=i,_[1]=a,_[2]=o,_[3]=r,L.clearBufferuiv(L.COLOR,0,_)):(v[0]=i,v[1]=a,v[2]=o,v[3]=r,L.clearBufferiv(L.COLOR,0,v))}else r|=L.COLOR_BUFFER_BIT}t&&(r|=L.DEPTH_BUFFER_BIT,this.state.buffers.depth.setMask(!0)),n&&(r|=L.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),r!==0&&L.clear(r)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.setNodesHandler=function(e){e.setRenderer(this),D=e},this.dispose=function(){t.removeEventListener(`webglcontextlost`,He,!1),t.removeEventListener(`webglcontextrestored`,Ue,!1),t.removeEventListener(`webglcontextcreationerror`,We,!1),Ne.dispose(),je.dispose(),V.dispose(),z.dispose(),Ee.dispose(),Oe.dispose(),Re.dispose(),ze.dispose(),ke.dispose(),Ve.dispose(),Ve.removeEventListener(`sessionstart`,U),Ve.removeEventListener(`sessionend`,Ze),Qe.stop()};function He(e){e.preventDefault(),$f(`WebGLRenderer: Context Lost.`),E=!0}function Ue(){$f(`WebGLRenderer: Context Restored.`),E=!1;let e=we.autoReset,t=Me.enabled,n=Me.autoUpdate,r=Me.needsUpdate,i=Me.type;Be(),we.autoReset=e,Me.enabled=t,Me.autoUpdate=n,Me.needsUpdate=r,Me.type=i}function We(e){X(`WebGLRenderer: A WebGL context could not be created. Reason: `,e.statusMessage)}function Ge(e){let t=e.target;t.removeEventListener(`dispose`,Ge),Ke(t)}function Ke(e){qe(e),z.remove(e)}function qe(e){let t=z.get(e).programs;t!==void 0&&(t.forEach(function(e){ke.releaseProgram(e)}),e.isShaderMaterial&&ke.releaseShaderCache(e))}this.renderBufferDirect=function(e,t,n,r,i,a){t===null&&(t=ve);let o=i.isMesh&&i.matrixWorld.determinantAffine()<0,s=W(e,t,n,r,i);R.setMaterial(r,o);let c=n.index,l=1;if(r.wireframe===!0){if(c=B.getWireframeAttribute(n),c===void 0)return;l=2}let u=n.drawRange,d=n.attributes.position,f=u.start*l,p=(u.start+u.count)*l;a!==null&&(f=Math.max(f,a.start*l),p=Math.min(p,(a.start+a.count)*l)),c===null?d!=null&&(f=Math.max(f,0),p=Math.min(p,d.count)):(f=Math.max(f,0),p=Math.min(p,c.count));let m=p-f;if(m<0||m===1/0)return;Re.setup(i,r,s,n,c);let h,g=Fe;if(c!==null&&(h=De.get(c),g=Ie,g.setIndex(h)),i.isMesh)r.wireframe===!0?(R.setLineWidth(r.wireframeLinewidth*be()),g.setMode(L.LINES)):g.setMode(L.TRIANGLES);else if(i.isLine){let e=r.linewidth;e===void 0&&(e=1),R.setLineWidth(e*be()),i.isLineSegments?g.setMode(L.LINES):i.isLineLoop?g.setMode(L.LINE_LOOP):g.setMode(L.LINE_STRIP)}else i.isPoints?g.setMode(L.POINTS):i.isSprite&&g.setMode(L.TRIANGLES);if(i.isBatchedMesh)if(Se.get(`WEBGL_multi_draw`))g.renderMultiDraw(i._multiDrawStarts,i._multiDrawCounts,i._multiDrawCount);else{let e=i._multiDrawStarts,t=i._multiDrawCounts,n=i._multiDrawCount,a=c?De.get(c).bytesPerElement:1,o=z.get(r).currentProgram.getUniforms();for(let r=0;r<n;r++)o.setValue(L,`_gl_DrawID`,r),g.render(e[r]/a,t[r])}else if(i.isInstancedMesh)g.renderInstances(f,m,i.count);else if(n.isInstancedBufferGeometry){let e=n._maxInstanceCount===void 0?1/0:n._maxInstanceCount,t=Math.min(n.instanceCount,e);g.renderInstances(f,m,t)}else g.render(f,m)};function Je(e,t,n){e.transparent===!0&&e.side===2&&e.forceSinglePass===!1?(e.side=1,e.needsUpdate=!0,it(e,t,n),e.side=0,e.needsUpdate=!0,it(e,t,n),e.side=2):it(e,t,n)}this.compile=function(e,t,n=null){n===null&&(n=e),x=V.get(n),x.init(t),C.push(x),n.traverseVisible(function(e){e.isLight&&e.layers.test(t.layers)&&(x.pushLight(e),e.castShadow&&x.pushShadow(e))}),e!==n&&e.traverseVisible(function(e){e.isLight&&e.layers.test(t.layers)&&(x.pushLight(e),e.castShadow&&x.pushShadow(e))}),x.setupLights();let r=new Set;return e.traverse(function(e){if(!(e.isMesh||e.isPoints||e.isLine||e.isSprite))return;let t=e.material;if(t)if(Array.isArray(t))for(let i=0;i<t.length;i++){let a=t[i];Je(a,n,e),r.add(a)}else Je(t,n,e),r.add(t)}),x=C.pop(),r},this.compileAsync=function(e,t,n=null){let r=this.compile(e,t,n);return new Promise(t=>{function n(){if(r.forEach(function(e){z.get(e).currentProgram.isReady()&&r.delete(e)}),r.size===0){t(e);return}setTimeout(n,10)}Se.get(`KHR_parallel_shader_compile`)===null?setTimeout(n,10):n()})};let Ye=null;function Xe(e){Ye&&Ye(e)}function U(){Qe.stop()}function Ze(){Qe.start()}let Qe=new T_;Qe.setAnimationLoop(Xe),typeof self<`u`&&Qe.setContext(self),this.setAnimationLoop=function(e){Ye=e,Ve.setAnimationLoop(e),e===null?Qe.stop():Qe.start()},Ve.addEventListener(`sessionstart`,U),Ve.addEventListener(`sessionend`,Ze),this.render=function(e,t){if(t!==void 0&&t.isCamera!==!0){X(`WebGLRenderer.render: camera is not an instance of THREE.Camera.`);return}if(E===!0)return;D!==null&&D.renderStart(e,t);let n=Ve.enabled===!0&&Ve.isPresenting===!0,r=w!==null&&(N===null||n)&&w.begin(T,N);if(e.matrixWorldAutoUpdate===!0&&e.updateMatrixWorld(),t.parent===null&&t.matrixWorldAutoUpdate===!0&&t.updateMatrixWorld(),Ve.enabled===!0&&Ve.isPresenting===!0&&(w===null||w.isCompositing()===!1)&&(Ve.cameraAutoUpdate===!0&&Ve.updateCamera(t),t=Ve.getCamera()),e.isScene===!0&&e.onBeforeRender(T,e,t,N),x=V.get(e,C.length),x.init(t),x.state.textureUnits=Te.getTextureUnits(),C.push(x),he.multiplyMatrices(t.projectionMatrix,t.matrixWorldInverse),pe.setFromProjectionMatrix(he,Kf,t.reversedDepth),me=this.localClippingEnabled,I=H.init(this.clippingPlanes,me),b=je.get(e,S.length),b.init(),S.push(b),Ve.enabled===!0&&Ve.isPresenting===!0){let e=T.xr.getDepthSensingMesh();e!==null&&$e(e,t,-1/0,T.sortObjects)}$e(e,t,0,T.sortObjects),b.finish(),T.sortObjects===!0&&b.sort(ce,le,t.reversedDepth),ye=Ve.enabled===!1||Ve.isPresenting===!1||Ve.hasDepthSensing()===!1,ye&&Ne.addToRenderList(b,e),this.info.render.frame++,this.info.autoReset===!0&&this.info.reset(),I===!0&&H.beginShadows();let i=x.state.shadowsArray;if(Me.render(i,e,t),I===!0&&H.endShadows(),(r&&w.hasRenderPass())===!1){let n=b.opaque,r=b.transmissive;if(x.setupLights(),t.isArrayCamera){let i=t.cameras;if(r.length>0)for(let t=0,a=i.length;t<a;t++){let a=i[t];tt(n,r,e,a)}ye&&Ne.render(e);for(let t=0,n=i.length;t<n;t++){let n=i[t];et(b,e,n,n.viewport)}}else r.length>0&&tt(n,r,e,t),ye&&Ne.render(e),et(b,e,t)}N!==null&&M===0&&(Te.updateMultisampleRenderTarget(N),Te.updateRenderTargetMipmap(N)),r&&w.end(T),e.isScene===!0&&e.onAfterRender(T,e,t),Re.resetDefaultState(),P=-1,ee=null,C.pop(),C.length>0?(x=C[C.length-1],Te.setTextureUnits(x.state.textureUnits),I===!0&&H.setGlobalState(T.clippingPlanes,x.state.camera)):x=null,S.pop(),b=S.length>0?S[S.length-1]:null,D!==null&&D.renderEnd()};function $e(e,t,n,r){if(e.visible===!1)return;if(e.layers.test(t.layers)){if(e.isGroup)n=e.renderOrder;else if(e.isLOD)e.autoUpdate===!0&&e.update(t);else if(e.isLightProbeGrid)x.pushLightProbeGrid(e);else if(e.isLight)x.pushLight(e),e.castShadow&&x.pushShadow(e);else if(e.isSprite){if(!e.frustumCulled||pe.intersectsSprite(e)){r&&_e.setFromMatrixPosition(e.matrixWorld).applyMatrix4(he);let t=Oe.update(e),i=e.material;i.visible&&b.push(e,t,i,n,_e.z,null)}}else if((e.isMesh||e.isLine||e.isPoints)&&(!e.frustumCulled||pe.intersectsObject(e))){let t=Oe.update(e),i=e.material;if(r&&(e.boundingSphere===void 0?(t.boundingSphere===null&&t.computeBoundingSphere(),_e.copy(t.boundingSphere.center)):(e.boundingSphere===null&&e.computeBoundingSphere(),_e.copy(e.boundingSphere.center)),_e.applyMatrix4(e.matrixWorld).applyMatrix4(he)),Array.isArray(i)){let r=t.groups;for(let a=0,o=r.length;a<o;a++){let o=r[a],s=i[o.materialIndex];s&&s.visible&&b.push(e,t,s,n,_e.z,o)}}else i.visible&&b.push(e,t,i,n,_e.z,null)}}let i=e.children;for(let e=0,a=i.length;e<a;e++)$e(i[e],t,n,r)}function et(e,t,n,r){let{opaque:i,transmissive:a,transparent:o}=e;x.setupLightsView(n),I===!0&&H.setGlobalState(T.clippingPlanes,n),r&&R.viewport(te.copy(r)),i.length>0&&nt(i,t,n),a.length>0&&nt(a,t,n),o.length>0&&nt(o,t,n),R.buffers.depth.setTest(!0),R.buffers.depth.setMask(!0),R.buffers.color.setMask(!0),R.setPolygonOffset(!1)}function tt(e,t,n,r){if((n.isScene===!0?n.overrideMaterial:null)!==null)return;if(x.state.transmissionRenderTarget[r.id]===void 0){let e=Se.has(`EXT_color_buffer_half_float`)||Se.has(`EXT_color_buffer_float`);x.state.transmissionRenderTarget[r.id]=new Fp(1,1,{generateMipmaps:!0,type:e?Nd:Ed,minFilter:Td,samples:Math.max(4,Ce.samples),stencilBuffer:i,resolveDepthBuffer:!1,resolveStencilBuffer:!1,colorSpace:Sp.workingColorSpace})}let a=x.state.transmissionRenderTarget[r.id],o=r.viewport||te;a.setSize(o.z*T.transmissionResolutionScale,o.w*T.transmissionResolutionScale);let s=T.getRenderTarget(),c=T.getActiveCubeFace(),l=T.getActiveMipmapLevel();T.setRenderTarget(a),T.getClearColor(ie),ae=T.getClearAlpha(),ae<1&&T.setClearColor(16777215,.5),T.clear(),ye&&Ne.render(n);let u=T.toneMapping;T.toneMapping=0;let d=r.viewport;if(r.viewport!==void 0&&(r.viewport=void 0),x.setupLightsView(r),I===!0&&H.setGlobalState(T.clippingPlanes,r),nt(e,n,r),Te.updateMultisampleRenderTarget(a),Te.updateRenderTargetMipmap(a),Se.has(`WEBGL_multisampled_render_to_texture`)===!1){let e=!1;for(let i=0,a=t.length;i<a;i++){let{object:a,geometry:o,material:s,group:c}=t[i];if(s.side===2&&a.layers.test(r.layers)){let t=s.side;s.side=1,s.needsUpdate=!0,rt(a,n,r,o,s,c),s.side=t,s.needsUpdate=!0,e=!0}}e===!0&&(Te.updateMultisampleRenderTarget(a),Te.updateRenderTargetMipmap(a))}T.setRenderTarget(s,c,l),T.setClearColor(ie,ae),d!==void 0&&(r.viewport=d),T.toneMapping=u}function nt(e,t,n){let r=t.isScene===!0?t.overrideMaterial:null;for(let i=0,a=e.length;i<a;i++){let a=e[i],{object:o,geometry:s,group:c}=a,l=a.material;l.allowOverride===!0&&r!==null&&(l=r),o.layers.test(n.layers)&&rt(o,t,n,s,l,c)}}function rt(e,t,n,r,i,a){e.onBeforeRender(T,t,n,r,i,a),e.modelViewMatrix.multiplyMatrices(n.matrixWorldInverse,e.matrixWorld),e.normalMatrix.getNormalMatrix(e.modelViewMatrix),i.onBeforeRender(T,t,n,r,e,a),i.transparent===!0&&i.side===2&&i.forceSinglePass===!1?(i.side=1,i.needsUpdate=!0,T.renderBufferDirect(n,t,r,i,e,a),i.side=0,i.needsUpdate=!0,T.renderBufferDirect(n,t,r,i,e,a),i.side=2):T.renderBufferDirect(n,t,r,i,e,a),e.onAfterRender(T,t,n,r,i,a)}function it(e,t,n){t.isScene!==!0&&(t=ve);let r=z.get(e),i=x.state.lights,a=x.state.shadowsArray,o=i.state.version,s=ke.getParameters(e,i.state,a,t,n,x.state.lightProbeGridArray),c=ke.getProgramCacheKey(s),l=r.programs;r.environment=e.isMeshStandardMaterial||e.isMeshLambertMaterial||e.isMeshPhongMaterial?t.environment:null,r.fog=t.fog;let u=e.isMeshStandardMaterial||e.isMeshLambertMaterial&&!e.envMap||e.isMeshPhongMaterial&&!e.envMap;r.envMap=Ee.get(e.envMap||r.environment,u),r.envMapRotation=r.environment!==null&&e.envMap===null?t.environmentRotation:e.envMapRotation,l===void 0&&(e.addEventListener(`dispose`,Ge),l=new Map,r.programs=l);let d=l.get(c);if(d!==void 0){if(r.currentProgram===d&&r.lightsStateVersion===o)return ot(e,s),d}else s.uniforms=ke.getUniforms(e),D!==null&&e.isNodeMaterial&&D.build(e,n,s),e.onBeforeCompile(s,T),d=ke.acquireProgram(s,c),l.set(c,d),r.uniforms=s.uniforms;let f=r.uniforms;return(!e.isShaderMaterial&&!e.isRawShaderMaterial||e.clipping===!0)&&(f.clippingPlanes=H.uniform),ot(e,s),r.needsLights=lt(e),r.lightsStateVersion=o,r.needsLights&&(f.ambientLightColor.value=i.state.ambient,f.lightProbe.value=i.state.probe,f.directionalLights.value=i.state.directional,f.directionalLightShadows.value=i.state.directionalShadow,f.spotLights.value=i.state.spot,f.spotLightShadows.value=i.state.spotShadow,f.rectAreaLights.value=i.state.rectArea,f.ltc_1.value=i.state.rectAreaLTC1,f.ltc_2.value=i.state.rectAreaLTC2,f.pointLights.value=i.state.point,f.pointLightShadows.value=i.state.pointShadow,f.hemisphereLights.value=i.state.hemi,f.directionalShadowMatrix.value=i.state.directionalShadowMatrix,f.spotLightMatrix.value=i.state.spotLightMatrix,f.spotLightMap.value=i.state.spotLightMap,f.pointShadowMatrix.value=i.state.pointShadowMatrix),r.lightProbeGrid=x.state.lightProbeGridArray.length>0,r.currentProgram=d,r.uniformsList=null,d}function at(e){if(e.uniformsList===null){let t=e.currentProgram.getUniforms();e.uniformsList=yy.seqWithValue(t.seq,e.uniforms)}return e.uniformsList}function ot(e,t){let n=z.get(e);n.outputColorSpace=t.outputColorSpace,n.batching=t.batching,n.batchingColor=t.batchingColor,n.instancing=t.instancing,n.instancingColor=t.instancingColor,n.instancingMorph=t.instancingMorph,n.skinning=t.skinning,n.morphTargets=t.morphTargets,n.morphNormals=t.morphNormals,n.morphColors=t.morphColors,n.morphTargetsCount=t.morphTargetsCount,n.numClippingPlanes=t.numClippingPlanes,n.numIntersection=t.numClipIntersection,n.vertexAlphas=t.vertexAlphas,n.vertexTangents=t.vertexTangents,n.toneMapping=t.toneMapping}function st(e,t){if(e.length===0)return null;if(e.length===1)return e[0].texture===null?null:e[0];y.setFromMatrixPosition(t.matrixWorld);for(let t=0,n=e.length;t<n;t++){let n=e[t];if(n.texture!==null&&n.boundingBox.containsPoint(y))return n}return null}function W(e,t,n,r,i){t.isScene!==!0&&(t=ve),Te.resetTextureUnits();let a=t.fog,o=r.isMeshStandardMaterial||r.isMeshLambertMaterial||r.isMeshPhongMaterial?t.environment:null,s=N===null?T.outputColorSpace:N.isXRRenderTarget===!0?N.texture.colorSpace:Sp.workingColorSpace,c=r.isMeshStandardMaterial||r.isMeshLambertMaterial&&!r.envMap||r.isMeshPhongMaterial&&!r.envMap,l=Ee.get(r.envMap||o,c),u=r.vertexColors===!0&&!!n.attributes.color&&n.attributes.color.itemSize===4,d=!!n.attributes.tangent&&(!!r.normalMap||r.anisotropy>0),f=!!n.morphAttributes.position,p=!!n.morphAttributes.normal,m=!!n.morphAttributes.color,h=0;r.toneMapped&&(N===null||N.isXRRenderTarget===!0)&&(h=T.toneMapping);let g=n.morphAttributes.position||n.morphAttributes.normal||n.morphAttributes.color,_=g===void 0?0:g.length,v=z.get(r),y=x.state.lights;if(I===!0&&(me===!0||e!==ee)){let t=e===ee&&r.id===P;H.setState(r,e,t)}let b=!1;r.version===v.__version?v.needsLights&&v.lightsStateVersion!==y.state.version?b=!0:v.outputColorSpace===s?i.isBatchedMesh&&v.batching===!1||!i.isBatchedMesh&&v.batching===!0||i.isBatchedMesh&&v.batchingColor===!0&&i.colorTexture===null||i.isBatchedMesh&&v.batchingColor===!1&&i.colorTexture!==null||i.isInstancedMesh&&v.instancing===!1||!i.isInstancedMesh&&v.instancing===!0||i.isSkinnedMesh&&v.skinning===!1||!i.isSkinnedMesh&&v.skinning===!0||i.isInstancedMesh&&v.instancingColor===!0&&i.instanceColor===null||i.isInstancedMesh&&v.instancingColor===!1&&i.instanceColor!==null||i.isInstancedMesh&&v.instancingMorph===!0&&i.morphTexture===null||i.isInstancedMesh&&v.instancingMorph===!1&&i.morphTexture!==null?b=!0:v.envMap===l?r.fog===!0&&v.fog!==a||v.numClippingPlanes!==void 0&&(v.numClippingPlanes!==H.numPlanes||v.numIntersection!==H.numIntersection)?b=!0:v.vertexAlphas===u&&v.vertexTangents===d&&v.morphTargets===f&&v.morphNormals===p&&v.morphColors===m&&v.toneMapping===h&&v.morphTargetsCount===_?!!v.lightProbeGrid!=x.state.lightProbeGridArray.length>0&&(b=!0):b=!0:b=!0:b=!0:(b=!0,v.__version=r.version);let S=v.currentProgram;b===!0&&(S=it(r,t,i),D&&r.isNodeMaterial&&D.onUpdateProgram(r,S,v));let C=!1,w=!1,E=!1,O=S.getUniforms(),k=v.uniforms;if(R.useProgram(S.program)&&(C=!0,w=!0,E=!0),r.id!==P&&(P=r.id,w=!0),v.needsLights){let e=st(x.state.lightProbeGridArray,i);v.lightProbeGrid!==e&&(v.lightProbeGrid=e,w=!0)}if(C||ee!==e){R.buffers.depth.getReversed()&&e.reversedDepth!==!0&&(e._reversedDepth=!0,e.updateProjectionMatrix()),O.setValue(L,`projectionMatrix`,e.projectionMatrix),O.setValue(L,`viewMatrix`,e.matrixWorldInverse);let t=O.map.cameraPosition;t!==void 0&&t.setValue(L,ge.setFromMatrixPosition(e.matrixWorld)),Ce.logarithmicDepthBuffer&&O.setValue(L,`logDepthBufFC`,2/(Math.log(e.far+1)/Math.LN2)),(r.isMeshPhongMaterial||r.isMeshToonMaterial||r.isMeshLambertMaterial||r.isMeshBasicMaterial||r.isMeshStandardMaterial||r.isShaderMaterial)&&O.setValue(L,`isOrthographic`,e.isOrthographicCamera===!0),ee!==e&&(ee=e,w=!0,E=!0)}if(v.needsLights&&(y.state.directionalShadowMap.length>0&&O.setValue(L,`directionalShadowMap`,y.state.directionalShadowMap,Te),y.state.spotShadowMap.length>0&&O.setValue(L,`spotShadowMap`,y.state.spotShadowMap,Te),y.state.pointShadowMap.length>0&&O.setValue(L,`pointShadowMap`,y.state.pointShadowMap,Te)),i.isSkinnedMesh){O.setOptional(L,i,`bindMatrix`),O.setOptional(L,i,`bindMatrixInverse`);let e=i.skeleton;e&&(e.boneTexture===null&&e.computeBoneTexture(),O.setValue(L,`boneTexture`,e.boneTexture,Te))}i.isBatchedMesh&&(O.setOptional(L,i,`batchingTexture`),O.setValue(L,`batchingTexture`,i._matricesTexture,Te),O.setOptional(L,i,`batchingIdTexture`),O.setValue(L,`batchingIdTexture`,i._indirectTexture,Te),O.setOptional(L,i,`batchingColorTexture`),i._colorsTexture!==null&&O.setValue(L,`batchingColorTexture`,i._colorsTexture,Te));let A=n.morphAttributes;if((A.position!==void 0||A.normal!==void 0||A.color!==void 0)&&Pe.update(i,n,S),(w||v.receiveShadow!==i.receiveShadow)&&(v.receiveShadow=i.receiveShadow,O.setValue(L,`receiveShadow`,i.receiveShadow)),(r.isMeshStandardMaterial||r.isMeshLambertMaterial||r.isMeshPhongMaterial)&&r.envMap===null&&t.environment!==null&&(k.envMapIntensity.value=t.environmentIntensity),k.dfgLUT!==void 0&&(k.dfgLUT.value=Bb()),w){if(O.setValue(L,`toneMappingExposure`,T.toneMappingExposure),v.needsLights&&ct(k,E),a&&r.fog===!0&&Ae.refreshFogUniforms(k,a),Ae.refreshMaterialUniforms(k,r,se,oe,x.state.transmissionRenderTarget[e.id]),v.needsLights&&v.lightProbeGrid){let e=v.lightProbeGrid;k.probesSH.value=e.texture,k.probesMin.value.copy(e.boundingBox.min),k.probesMax.value.copy(e.boundingBox.max),k.probesResolution.value.copy(e.resolution)}yy.upload(L,at(v),k,Te)}if(r.isShaderMaterial&&r.uniformsNeedUpdate===!0&&(yy.upload(L,at(v),k,Te),r.uniformsNeedUpdate=!1),r.isSpriteMaterial&&O.setValue(L,`center`,i.center),O.setValue(L,`modelViewMatrix`,i.modelViewMatrix),O.setValue(L,`normalMatrix`,i.normalMatrix),O.setValue(L,`modelMatrix`,i.matrixWorld),r.uniformsGroups!==void 0){let e=r.uniformsGroups;for(let t=0,n=e.length;t<n;t++){let n=e[t];ze.update(n,S),ze.bind(n,S)}}return S}function ct(e,t){e.ambientLightColor.needsUpdate=t,e.lightProbe.needsUpdate=t,e.directionalLights.needsUpdate=t,e.directionalLightShadows.needsUpdate=t,e.pointLights.needsUpdate=t,e.pointLightShadows.needsUpdate=t,e.spotLights.needsUpdate=t,e.spotLightShadows.needsUpdate=t,e.rectAreaLights.needsUpdate=t,e.hemisphereLights.needsUpdate=t}function lt(e){return e.isMeshLambertMaterial||e.isMeshToonMaterial||e.isMeshPhongMaterial||e.isMeshStandardMaterial||e.isShadowMaterial||e.isShaderMaterial&&e.lights===!0}this.getActiveCubeFace=function(){return j},this.getActiveMipmapLevel=function(){return M},this.getRenderTarget=function(){return N},this.setRenderTargetTextures=function(e,t,n){let r=z.get(e);r.__autoAllocateDepthBuffer=e.resolveDepthBuffer===!1,r.__autoAllocateDepthBuffer===!1&&(r.__useRenderToTexture=!1),z.get(e.texture).__webglTexture=t,z.get(e.depthTexture).__webglTexture=r.__autoAllocateDepthBuffer?void 0:n,r.__hasExternalTextures=!0},this.setRenderTargetFramebuffer=function(e,t){let n=z.get(e);n.__webglFramebuffer=t,n.__useDefaultFramebuffer=t===void 0},this.setRenderTarget=function(e,t=0,n=0){N=e,j=t,M=n;let r=null,i=!1,a=!1;if(e){let o=z.get(e);if(o.__useDefaultFramebuffer!==void 0){R.bindFramebuffer(L.FRAMEBUFFER,o.__webglFramebuffer),te.copy(e.viewport),ne.copy(e.scissor),re=e.scissorTest,R.viewport(te),R.scissor(ne),R.setScissorTest(re),P=-1;return}else if(o.__webglFramebuffer===void 0)Te.setupRenderTarget(e);else if(o.__hasExternalTextures)Te.rebindTextures(e,z.get(e.texture).__webglTexture,z.get(e.depthTexture).__webglTexture);else if(e.depthBuffer){let t=e.depthTexture;if(o.__boundDepthTexture!==t){if(t!==null&&z.has(t)&&(e.width!==t.image.width||e.height!==t.image.height))throw Error(`THREE.WebGLRenderer: Attached DepthTexture is initialized to the incorrect size.`);Te.setupDepthRenderbuffer(e)}}let s=e.texture;(s.isData3DTexture||s.isDataArrayTexture||s.isCompressedArrayTexture)&&(a=!0);let c=z.get(e).__webglFramebuffer;e.isWebGLCubeRenderTarget?(r=Array.isArray(c[t])?c[t][n]:c[t],i=!0):r=e.samples>0&&Te.useMultisampledRTT(e)===!1?z.get(e).__webglMultisampledFramebuffer:Array.isArray(c)?c[n]:c,te.copy(e.viewport),ne.copy(e.scissor),re=e.scissorTest}else te.copy(ue).multiplyScalar(se).floor(),ne.copy(de).multiplyScalar(se).floor(),re=fe;if(n!==0&&(r=O),R.bindFramebuffer(L.FRAMEBUFFER,r)&&R.drawBuffers(e,r),R.viewport(te),R.scissor(ne),R.setScissorTest(re),i){let r=z.get(e.texture);L.framebufferTexture2D(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_CUBE_MAP_POSITIVE_X+t,r.__webglTexture,n)}else if(a){let r=t;for(let t=0;t<e.textures.length;t++){let i=z.get(e.textures[t]);L.framebufferTextureLayer(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0+t,i.__webglTexture,n,r)}}else if(e!==null&&n!==0){let t=z.get(e.texture);L.framebufferTexture2D(L.FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,t.__webglTexture,n)}P=-1},this.readRenderTargetPixels=function(e,t,n,r,i,a,o,s=0){if(!(e&&e.isWebGLRenderTarget)){X(`WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.`);return}let c=z.get(e).__webglFramebuffer;if(e.isWebGLCubeRenderTarget&&o!==void 0&&(c=c[o]),c){R.bindFramebuffer(L.FRAMEBUFFER,c);try{let o=e.textures[s],c=o.format,l=o.type;if(e.textures.length>1&&L.readBuffer(L.COLOR_ATTACHMENT0+s),!Ce.textureFormatReadable(c)){X(`WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.`);return}if(!Ce.textureTypeReadable(l)){X(`WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.`);return}t>=0&&t<=e.width-r&&n>=0&&n<=e.height-i&&L.readPixels(t,n,r,i,Le.convert(c),Le.convert(l),a)}finally{let e=N===null?null:z.get(N).__webglFramebuffer;R.bindFramebuffer(L.FRAMEBUFFER,e)}}},this.readRenderTargetPixelsAsync=async function(e,t,n,r,i,a,o,s=0){if(!(e&&e.isWebGLRenderTarget))throw Error(`THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.`);let c=z.get(e).__webglFramebuffer;if(e.isWebGLCubeRenderTarget&&o!==void 0&&(c=c[o]),c)if(t>=0&&t<=e.width-r&&n>=0&&n<=e.height-i){R.bindFramebuffer(L.FRAMEBUFFER,c);let o=e.textures[s],l=o.format,u=o.type;if(e.textures.length>1&&L.readBuffer(L.COLOR_ATTACHMENT0+s),!Ce.textureFormatReadable(l))throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in RGBA or implementation defined format.`);if(!Ce.textureTypeReadable(u))throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in UnsignedByteType or implementation defined type.`);let d=L.createBuffer();L.bindBuffer(L.PIXEL_PACK_BUFFER,d),L.bufferData(L.PIXEL_PACK_BUFFER,a.byteLength,L.STREAM_READ),L.readPixels(t,n,r,i,Le.convert(l),Le.convert(u),0);let f=N===null?null:z.get(N).__webglFramebuffer;R.bindFramebuffer(L.FRAMEBUFFER,f);let p=L.fenceSync(L.SYNC_GPU_COMMANDS_COMPLETE,0);return L.flush(),await np(L,p,4),L.bindBuffer(L.PIXEL_PACK_BUFFER,d),L.getBufferSubData(L.PIXEL_PACK_BUFFER,0,a),L.deleteBuffer(d),L.deleteSync(p),a}else throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: requested read bounds are out of range.`)},this.copyFramebufferToTexture=function(e,t=null,n=0){let r=2**-n,i=Math.floor(e.image.width*r),a=Math.floor(e.image.height*r),o=t===null?0:t.x,s=t===null?0:t.y;Te.setTexture2D(e,0),L.copyTexSubImage2D(L.TEXTURE_2D,n,0,0,o,s,i,a),R.unbindTexture()},this.copyTextureToTexture=function(e,t,n=null,r=null,i=0,a=0){let o,s,c,l,u,d,f,p,m,h=e.isCompressedTexture?e.mipmaps[a]:e.image;if(n!==null)o=n.max.x-n.min.x,s=n.max.y-n.min.y,c=n.isBox3?n.max.z-n.min.z:1,l=n.min.x,u=n.min.y,d=n.isBox3?n.min.z:0;else{let t=2**-i;o=Math.floor(h.width*t),s=Math.floor(h.height*t),c=e.isDataArrayTexture?h.depth:e.isData3DTexture?Math.floor(h.depth*t):1,l=0,u=0,d=0}r===null?(f=0,p=0,m=0):(f=r.x,p=r.y,m=r.z);let g=Le.convert(t.format),_=Le.convert(t.type),v;t.isData3DTexture?(Te.setTexture3D(t,0),v=L.TEXTURE_3D):t.isDataArrayTexture||t.isCompressedArrayTexture?(Te.setTexture2DArray(t,0),v=L.TEXTURE_2D_ARRAY):(Te.setTexture2D(t,0),v=L.TEXTURE_2D),R.activeTexture(L.TEXTURE0),R.pixelStorei(L.UNPACK_FLIP_Y_WEBGL,t.flipY),R.pixelStorei(L.UNPACK_PREMULTIPLY_ALPHA_WEBGL,t.premultiplyAlpha),R.pixelStorei(L.UNPACK_ALIGNMENT,t.unpackAlignment);let y=R.getParameter(L.UNPACK_ROW_LENGTH),b=R.getParameter(L.UNPACK_IMAGE_HEIGHT),x=R.getParameter(L.UNPACK_SKIP_PIXELS),S=R.getParameter(L.UNPACK_SKIP_ROWS),C=R.getParameter(L.UNPACK_SKIP_IMAGES);R.pixelStorei(L.UNPACK_ROW_LENGTH,h.width),R.pixelStorei(L.UNPACK_IMAGE_HEIGHT,h.height),R.pixelStorei(L.UNPACK_SKIP_PIXELS,l),R.pixelStorei(L.UNPACK_SKIP_ROWS,u),R.pixelStorei(L.UNPACK_SKIP_IMAGES,d);let w=e.isDataArrayTexture||e.isData3DTexture,T=t.isDataArrayTexture||t.isData3DTexture;if(e.isDepthTexture){let n=z.get(e),r=z.get(t),h=z.get(n.__renderTarget),g=z.get(r.__renderTarget);R.bindFramebuffer(L.READ_FRAMEBUFFER,h.__webglFramebuffer),R.bindFramebuffer(L.DRAW_FRAMEBUFFER,g.__webglFramebuffer);for(let n=0;n<c;n++)w&&(L.framebufferTextureLayer(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,z.get(e).__webglTexture,i,d+n),L.framebufferTextureLayer(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,z.get(t).__webglTexture,a,m+n)),L.blitFramebuffer(l,u,o,s,f,p,o,s,L.DEPTH_BUFFER_BIT,L.NEAREST);R.bindFramebuffer(L.READ_FRAMEBUFFER,null),R.bindFramebuffer(L.DRAW_FRAMEBUFFER,null)}else if(i!==0||e.isRenderTargetTexture||z.has(e)){let n=z.get(e),r=z.get(t);R.bindFramebuffer(L.READ_FRAMEBUFFER,k),R.bindFramebuffer(L.DRAW_FRAMEBUFFER,A);for(let e=0;e<c;e++)w?L.framebufferTextureLayer(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,n.__webglTexture,i,d+e):L.framebufferTexture2D(L.READ_FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,n.__webglTexture,i),T?L.framebufferTextureLayer(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,r.__webglTexture,a,m+e):L.framebufferTexture2D(L.DRAW_FRAMEBUFFER,L.COLOR_ATTACHMENT0,L.TEXTURE_2D,r.__webglTexture,a),i===0?T?L.copyTexSubImage3D(v,a,f,p,m+e,l,u,o,s):L.copyTexSubImage2D(v,a,f,p,l,u,o,s):L.blitFramebuffer(l,u,o,s,f,p,o,s,L.COLOR_BUFFER_BIT,L.NEAREST);R.bindFramebuffer(L.READ_FRAMEBUFFER,null),R.bindFramebuffer(L.DRAW_FRAMEBUFFER,null)}else T?e.isDataTexture||e.isData3DTexture?L.texSubImage3D(v,a,f,p,m,o,s,c,g,_,h.data):t.isCompressedArrayTexture?L.compressedTexSubImage3D(v,a,f,p,m,o,s,c,g,h.data):L.texSubImage3D(v,a,f,p,m,o,s,c,g,_,h):e.isDataTexture?L.texSubImage2D(L.TEXTURE_2D,a,f,p,o,s,g,_,h.data):e.isCompressedTexture?L.compressedTexSubImage2D(L.TEXTURE_2D,a,f,p,h.width,h.height,g,h.data):L.texSubImage2D(L.TEXTURE_2D,a,f,p,o,s,g,_,h);R.pixelStorei(L.UNPACK_ROW_LENGTH,y),R.pixelStorei(L.UNPACK_IMAGE_HEIGHT,b),R.pixelStorei(L.UNPACK_SKIP_PIXELS,x),R.pixelStorei(L.UNPACK_SKIP_ROWS,S),R.pixelStorei(L.UNPACK_SKIP_IMAGES,C),a===0&&t.generateMipmaps&&L.generateMipmap(v),R.unbindTexture()},this.initRenderTarget=function(e){z.get(e).__webglFramebuffer===void 0&&Te.setupRenderTarget(e)},this.initTexture=function(e){e.isCubeTexture?Te.setTextureCube(e,0):e.isData3DTexture?Te.setTexture3D(e,0):e.isDataArrayTexture||e.isCompressedArrayTexture?Te.setTexture2DArray(e,0):Te.setTexture2D(e,0),R.unbindTexture()},this.resetState=function(){j=0,M=0,N=null,R.reset(),Re.reset()},typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}get coordinateSystem(){return Kf}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(e){this._outputColorSpace=e;let t=this.getContext();t.drawingBufferColorSpace=Sp._getDrawingBufferColorSpace(e),t.unpackColorSpace=Sp._getUnpackColorSpace()}},Hb=class extends hh{constructor(e=50,t=10,n=!0,r=!0,i=!0,a=!0,o=!0){let s=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,3,16,17,18,7,19,20,21,11,22,23,24,15,25,26,27,18,28,29,30,21,31,32,33,24,34,35,36,27,37,38,39,30,40,41,0,33,42,43,4,36,44,45,8,39,46,47,12,12,13,14,15,48,49,50,51,52,53,54,55,56,57,58,59,15,25,26,27,51,60,61,62,55,63,64,65,59,66,67,68,27,37,38,39,62,69,70,71,65,72,73,74,68,75,76,77,39,46,47,12,71,78,79,48,74,80,81,52,77,82,83,56,56,57,58,59,84,85,86,87,88,89,90,91,92,93,94,95,59,66,67,68,87,96,97,98,91,99,100,101,95,102,103,104,68,75,76,77,98,105,106,107,101,108,109,110,104,111,112,113,77,82,83,56,107,114,115,84,110,116,117,88,113,118,119,92,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,123,136,137,120,127,138,139,124,131,140,141,128,135,142,143,132,132,133,134,135,144,145,146,147,148,149,150,151,68,152,153,154,135,142,143,132,147,155,156,144,151,157,158,148,154,159,160,68,161,162,163,164,165,166,167,168,169,170,171,172,173,174,175,176,164,177,178,161,168,179,180,165,172,181,182,169,176,183,184,173,173,174,175,176,185,186,187,188,189,190,191,192,193,194,195,196,176,183,184,173,188,197,198,185,192,199,200,189,196,201,202,193,203,203,203,203,204,205,206,207,208,208,208,208,209,210,211,212,203,203,203,203,207,213,214,215,208,208,208,208,212,216,217,218,203,203,203,203,215,219,220,221,208,208,208,208,218,222,223,224,203,203,203,203,221,225,226,204,208,208,208,208,224,227,228,209,209,210,211,212,229,230,231,232,233,234,235,236,237,238,239,240,212,216,217,218,232,241,242,243,236,244,245,246,240,247,248,249,218,222,223,224,243,250,251,252,246,253,254,255,249,256,257,258,224,227,228,209,252,259,260,229,255,261,262,233,258,263,264,237,265,265,265,265,266,267,268,269,270,271,272,273,92,119,118,113,265,265,265,265,269,274,275,276,273,277,278,279,113,112,111,104,265,265,265,265,276,280,281,282,279,283,284,285,104,103,102,95,265,265,265,265,282,286,287,266,285,288,289,270,95,94,93,92],c=[1.4,0,2.4,1.4,-.784,2.4,.784,-1.4,2.4,0,-1.4,2.4,1.3375,0,2.53125,1.3375,-.749,2.53125,.749,-1.3375,2.53125,0,-1.3375,2.53125,1.4375,0,2.53125,1.4375,-.805,2.53125,.805,-1.4375,2.53125,0,-1.4375,2.53125,1.5,0,2.4,1.5,-.84,2.4,.84,-1.5,2.4,0,-1.5,2.4,-.784,-1.4,2.4,-1.4,-.784,2.4,-1.4,0,2.4,-.749,-1.3375,2.53125,-1.3375,-.749,2.53125,-1.3375,0,2.53125,-.805,-1.4375,2.53125,-1.4375,-.805,2.53125,-1.4375,0,2.53125,-.84,-1.5,2.4,-1.5,-.84,2.4,-1.5,0,2.4,-1.4,.784,2.4,-.784,1.4,2.4,0,1.4,2.4,-1.3375,.749,2.53125,-.749,1.3375,2.53125,0,1.3375,2.53125,-1.4375,.805,2.53125,-.805,1.4375,2.53125,0,1.4375,2.53125,-1.5,.84,2.4,-.84,1.5,2.4,0,1.5,2.4,.784,1.4,2.4,1.4,.784,2.4,.749,1.3375,2.53125,1.3375,.749,2.53125,.805,1.4375,2.53125,1.4375,.805,2.53125,.84,1.5,2.4,1.5,.84,2.4,1.75,0,1.875,1.75,-.98,1.875,.98,-1.75,1.875,0,-1.75,1.875,2,0,1.35,2,-1.12,1.35,1.12,-2,1.35,0,-2,1.35,2,0,.9,2,-1.12,.9,1.12,-2,.9,0,-2,.9,-.98,-1.75,1.875,-1.75,-.98,1.875,-1.75,0,1.875,-1.12,-2,1.35,-2,-1.12,1.35,-2,0,1.35,-1.12,-2,.9,-2,-1.12,.9,-2,0,.9,-1.75,.98,1.875,-.98,1.75,1.875,0,1.75,1.875,-2,1.12,1.35,-1.12,2,1.35,0,2,1.35,-2,1.12,.9,-1.12,2,.9,0,2,.9,.98,1.75,1.875,1.75,.98,1.875,1.12,2,1.35,2,1.12,1.35,1.12,2,.9,2,1.12,.9,2,0,.45,2,-1.12,.45,1.12,-2,.45,0,-2,.45,1.5,0,.225,1.5,-.84,.225,.84,-1.5,.225,0,-1.5,.225,1.5,0,.15,1.5,-.84,.15,.84,-1.5,.15,0,-1.5,.15,-1.12,-2,.45,-2,-1.12,.45,-2,0,.45,-.84,-1.5,.225,-1.5,-.84,.225,-1.5,0,.225,-.84,-1.5,.15,-1.5,-.84,.15,-1.5,0,.15,-2,1.12,.45,-1.12,2,.45,0,2,.45,-1.5,.84,.225,-.84,1.5,.225,0,1.5,.225,-1.5,.84,.15,-.84,1.5,.15,0,1.5,.15,1.12,2,.45,2,1.12,.45,.84,1.5,.225,1.5,.84,.225,.84,1.5,.15,1.5,.84,.15,-1.6,0,2.025,-1.6,-.3,2.025,-1.5,-.3,2.25,-1.5,0,2.25,-2.3,0,2.025,-2.3,-.3,2.025,-2.5,-.3,2.25,-2.5,0,2.25,-2.7,0,2.025,-2.7,-.3,2.025,-3,-.3,2.25,-3,0,2.25,-2.7,0,1.8,-2.7,-.3,1.8,-3,-.3,1.8,-3,0,1.8,-1.5,.3,2.25,-1.6,.3,2.025,-2.5,.3,2.25,-2.3,.3,2.025,-3,.3,2.25,-2.7,.3,2.025,-3,.3,1.8,-2.7,.3,1.8,-2.7,0,1.575,-2.7,-.3,1.575,-3,-.3,1.35,-3,0,1.35,-2.5,0,1.125,-2.5,-.3,1.125,-2.65,-.3,.9375,-2.65,0,.9375,-2,-.3,.9,-1.9,-.3,.6,-1.9,0,.6,-3,.3,1.35,-2.7,.3,1.575,-2.65,.3,.9375,-2.5,.3,1.125,-1.9,.3,.6,-2,.3,.9,1.7,0,1.425,1.7,-.66,1.425,1.7,-.66,.6,1.7,0,.6,2.6,0,1.425,2.6,-.66,1.425,3.1,-.66,.825,3.1,0,.825,2.3,0,2.1,2.3,-.25,2.1,2.4,-.25,2.025,2.4,0,2.025,2.7,0,2.4,2.7,-.25,2.4,3.3,-.25,2.4,3.3,0,2.4,1.7,.66,.6,1.7,.66,1.425,3.1,.66,.825,2.6,.66,1.425,2.4,.25,2.025,2.3,.25,2.1,3.3,.25,2.4,2.7,.25,2.4,2.8,0,2.475,2.8,-.25,2.475,3.525,-.25,2.49375,3.525,0,2.49375,2.9,0,2.475,2.9,-.15,2.475,3.45,-.15,2.5125,3.45,0,2.5125,2.8,0,2.4,2.8,-.15,2.4,3.2,-.15,2.4,3.2,0,2.4,3.525,.25,2.49375,2.8,.25,2.475,3.45,.15,2.5125,2.9,.15,2.475,3.2,.15,2.4,2.8,.15,2.4,0,0,3.15,.8,0,3.15,.8,-.45,3.15,.45,-.8,3.15,0,-.8,3.15,0,0,2.85,.2,0,2.7,.2,-.112,2.7,.112,-.2,2.7,0,-.2,2.7,-.45,-.8,3.15,-.8,-.45,3.15,-.8,0,3.15,-.112,-.2,2.7,-.2,-.112,2.7,-.2,0,2.7,-.8,.45,3.15,-.45,.8,3.15,0,.8,3.15,-.2,.112,2.7,-.112,.2,2.7,0,.2,2.7,.45,.8,3.15,.8,.45,3.15,.112,.2,2.7,.2,.112,2.7,.4,0,2.55,.4,-.224,2.55,.224,-.4,2.55,0,-.4,2.55,1.3,0,2.55,1.3,-.728,2.55,.728,-1.3,2.55,0,-1.3,2.55,1.3,0,2.4,1.3,-.728,2.4,.728,-1.3,2.4,0,-1.3,2.4,-.224,-.4,2.55,-.4,-.224,2.55,-.4,0,2.55,-.728,-1.3,2.55,-1.3,-.728,2.55,-1.3,0,2.55,-.728,-1.3,2.4,-1.3,-.728,2.4,-1.3,0,2.4,-.4,.224,2.55,-.224,.4,2.55,0,.4,2.55,-1.3,.728,2.55,-.728,1.3,2.55,0,1.3,2.55,-1.3,.728,2.4,-.728,1.3,2.4,0,1.3,2.4,.224,.4,2.55,.4,.224,2.55,.728,1.3,2.55,1.3,.728,2.55,.728,1.3,2.4,1.3,.728,2.4,0,0,0,1.425,0,0,1.425,.798,0,.798,1.425,0,0,1.425,0,1.5,0,.075,1.5,.84,.075,.84,1.5,.075,0,1.5,.075,-.798,1.425,0,-1.425,.798,0,-1.425,0,0,-.84,1.5,.075,-1.5,.84,.075,-1.5,0,.075,-1.425,-.798,0,-.798,-1.425,0,0,-1.425,0,-1.5,-.84,.075,-.84,-1.5,.075,0,-1.5,.075,.798,-1.425,0,1.425,-.798,0,.84,-1.5,.075,1.5,-.84,.075];super(),t=Math.max(2,Math.floor(t));let l=1.3,u=3.15*(o?1:l)/2,d=e/u,f=n?(8*t-4)*t:0;f+=r?(16*t-4)*t:0,f+=i?40*t*t:0;let p=new Uint32Array(f*3),m=n?4:0;m+=r?8:0,m+=i?20:0,m*=(t+1)*(t+1);let h=new Float32Array(m*3),g=new Float32Array(m*3),_=new Float32Array(m*2),v=new Rp;v.set(-1,3,-3,1,3,-6,3,0,-3,3,0,0,1,0,0,0);let y=[],b=[],x=[],S=[],C=[],w=[],T=[],E=[],D=[],O=new Z,k,A,j,M,N=0,P=0,ee=new Z,te=new Rp,ne=new Rp,re=new Np,ie=new Np,ae=new Np,F=new Np,oe=new Z,se=new Z,ce=v.clone();ce.transpose();let le=(e,t,n)=>!(h[e*3]===h[t*3]&&h[e*3+1]===h[t*3+1]&&h[e*3+2]===h[t*3+2]||h[e*3]===h[n*3]&&h[e*3+1]===h[n*3+1]&&h[e*3+2]===h[n*3+2]||h[t*3]===h[n*3]&&h[t*3+1]===h[n*3+1]&&h[t*3+2]===h[n*3+2]);for(let e=0;e<3;e++)w[e]=new Rp;let ue=i?0:20,de=n?32:28,fe=t+1,pe=0,I=0,me=0,he=0,ge=0;for(let e=ue;e<de;e++)if(r||e<20||e>=28){for(let t=0;t<3;t++){for(let n=0;n<4;n++)for(let r=0;r<4;r++)y[r*4+n]=c[s[e*16+n*4+r]*3+t],a&&e>=20&&e<28&&t!==2&&(y[r*4+n]*=1.077),!o&&t===2&&(y[r*4+n]*=l);te.set(y[0],y[1],y[2],y[3],y[4],y[5],y[6],y[7],y[8],y[9],y[10],y[11],y[12],y[13],y[14],y[15]),ne.multiplyMatrices(te,v),w[t].multiplyMatrices(ce,ne)}for(let e=0;e<=t;e++){let n=e/t;for(let e=0;e<=t;e++){let r=e/t;for(M=4,A=j=1;M--;)b[M]=A,x[M]=j,A*=n,j*=r,M===3?(S[M]=C[M]=0,N=P=1):(S[M]=N*(3-M),C[M]=P*(3-M),N*=n,P*=r);re.fromArray(b),ie.fromArray(x),ae.fromArray(S),F.fromArray(C);for(let e=0;e<3;e++)k=re.clone(),k.applyMatrix4(w[e]),T[e]=k.dot(ie),k=ae.clone(),k.applyMatrix4(w[e]),E[e]=k.dot(ie),k=re.clone(),k.applyMatrix4(w[e]),D[e]=k.dot(F);oe.fromArray(E),se.fromArray(D),O.crossVectors(se,oe),O.normalize(),T[0]===0&&T[1]===0?ee.set(0,T[2]>u?1:-1,0):ee.set(O.x,O.z,-O.y),h[I++]=d*T[0],h[I++]=d*(T[2]-u),h[I++]=-d*T[1],g[me++]=ee.x,g[me++]=ee.y,g[me++]=ee.z,_[he++]=1-r,_[he++]=1-n}}for(let e=0;e<t;e++)for(let n=0;n<t;n++){let t=pe*fe*fe+e*fe+n,r=t+1,i=r+fe,a=t+fe;le(t,r,i)&&(p[ge++]=t,p[ge++]=r,p[ge++]=i),le(t,i,a)&&(p[ge++]=t,p[ge++]=i,p[ge++]=a)}pe++}this.setIndex(new eh(p,1)),this.setAttribute(`position`,new eh(h,3)),this.setAttribute(`normal`,new eh(g,3)),this.setAttribute(`uv`,new eh(_,2)),this.computeBoundingSphere()}};function Ub(e){let t=Math.abs(J(e,`radius`)),n=J(e,`segments`),r=+!!yu(e,`smooth`),i=new xu;if(t===0)return i.build();let a=new Hb(t,n,!0,!0,!0,!0,!0),o=a.getAttribute(`position`),s=n+1,c=s*s,l=o.count/c,u=new Uint32Array(o.count),d=new Map,f=1e5/t,p=1/0;for(let e=0;e<o.count;e+=1){let t=o.getX(e),n=-o.getZ(e),r=o.getY(e);p=Math.min(p,r);let a=`${Math.round(t*f)},${Math.round(n*f)},${Math.round(r*f)}`,s=d.get(a);s===void 0&&(s=i.vertex(t,n,r),d.set(a,s)),u[e]=s}for(let e=0;e<l;e+=1)for(let t=0;t<n;t+=1)for(let a=0;a<n;a+=1){let n=e*c+t*s+a,o=n+1,l=o+s,d=n+s;i.face([u[n],u[o],u[l],u[d]],r)}a.dispose();let m=i.build();for(let e=2;e<m.positions.length;e+=3)m.positions[e]=m.positions[e]-p;return m}var Wb=[`box`,`cone`,`sphere`,`geosphere`,`cylinder`,`tube`,`torus`,`pyramid`,`teapot`,`plane`],Gb=fu(`smooth`,`Smooth`,!0),Kb={box:{label:`Box`,prefix:`Box`,build:rd,params:[uu(`length`,`Length`,50),uu(`width`,`Width`,50),uu(`height`,`Height`,50,!0),du(`length_segments`,`Length Segs`,1,1,100),du(`width_segments`,`Width Segs`,1,1,100),du(`height_segments`,`Height Segs`,1,1,100)]},cone:{label:`Cone`,prefix:`Cone`,build:md,params:[uu(`radius1`,`Radius 1`,25),uu(`radius2`,`Radius 2`,0),uu(`height`,`Height`,50,!0),du(`height_segments`,`Height Segments`,5,1,200),du(`cap_segments`,`Cap Segments`,1,1,100),du(`sides`,`Sides`,24,3,200),Gb]},sphere:{label:`Sphere`,prefix:`Sphere`,build:sd,params:[uu(`radius`,`Radius`,25),du(`segments`,`Segments`,32,4,200),Gb]},geosphere:{label:`GeoSphere`,prefix:`GeoSphere`,build:cd,params:[uu(`radius`,`Radius`,25),du(`segments`,`Segments`,4,1,32),Gb]},cylinder:{label:`Cylinder`,prefix:`Cylinder`,build:pd,params:[uu(`radius`,`Radius`,25),uu(`height`,`Height`,50,!0),du(`height_segments`,`Height Segments`,5,1,200),du(`cap_segments`,`Cap Segments`,1,1,100),du(`sides`,`Sides`,18,3,200),Gb]},tube:{label:`Tube`,prefix:`Tube`,build:hd,params:[uu(`radius1`,`Radius 1`,25),uu(`radius2`,`Radius 2`,15),uu(`height`,`Height`,50,!0),du(`height_segments`,`Height Segments`,5,1,200),du(`cap_segments`,`Cap Segments`,1,1,100),du(`sides`,`Sides`,18,3,200),Gb]},torus:{label:`Torus`,prefix:`Torus`,build:gd,params:[uu(`radius1`,`Radius 1`,25),uu(`radius2`,`Radius 2`,10),du(`segments`,`Segments`,24,3,200),du(`sides`,`Sides`,12,3,200),Gb]},pyramid:{label:`Pyramid`,prefix:`Pyramid`,build:ad,params:[uu(`width`,`Width`,50),uu(`depth`,`Depth`,50),uu(`height`,`Height`,50,!0)]},teapot:{label:`Teapot`,prefix:`Teapot`,build:Ub,params:[uu(`radius`,`Radius`,25),du(`segments`,`Segments`,4,1,32),Gb]},plane:{label:`Plane`,prefix:`Plane`,build:id,params:[uu(`length`,`Length`,50),uu(`width`,`Width`,50),du(`length_segments`,`Length Segs`,4,1,200),du(`width_segments`,`Width Segs`,4,1,200)]}};function qb(e){return typeof e==`string`&&Wb.includes(e)}function Jb(e,t){return Kb[e].build(t)}var Yb=new Map,Xb=64*1024*1024,Zb=0;function Qb(e,t){let n=Yb.get(t);if(n?.kind===e)return Yb.delete(t),Yb.set(t,n),n.mesh;n&&(Yb.delete(t),Zb-=n.bytes);let r=Jb(e,t),i=r.positions.byteLength+r.faceStarts.byteLength+r.faceVertices.byteLength+r.smoothing.byteLength;Yb.set(t,{kind:e,mesh:r,bytes:i}),Zb+=i;for(let[e,n]of Yb){if(Zb<=Xb||e===t)break;Yb.delete(e),Zb-=n.bytes}return r}var $b={position:[0,0,0],rotation:[0,0,0],scale:[1,1,1]},ex=class extends Error{},tx=/^[A-Za-z0-9_-]{1,40}$/,nx=/^#[0-9a-f]{6}$/i,rx=new Set([`id`,`name`,`kind`,`params`,`transform`,`color`,`hidden`,`frozen`,`modifiers`]),ix=new Set([`id`,`kind`,`enabled`,`params`]),ax=1e9,ox={min:1e-6,max:1e6};function sx(e){let t=Math.round(e*1e9)/1e9;return t===0?0:t}function cx(e){return sx(Math.min(ax,Math.max(-1e9,e)))}function lx(e){let t=Math.min(ox.max,Math.max(ox.min,Math.abs(e)));return e<0?-t:t}var ux=[9055202,1743472,15049994,3961800,12597547,3055551,8827676,14243739,8215224,14711595,2465918,10921638];function dx(e){if(typeof e!=`object`||!e||Array.isArray(e))throw new ex(`A scene node is malformed.`);let t=e,n=typeof t.id==`string`&&tx.test(t.id)?t.id:void 0,r=typeof t.name==`string`?t.name:``;if(!n)throw new ex(`A scene node has no valid id.`);if(!qb(t.kind))return{type:`foreign`,id:n,name:r||n,kind:String(t.kind??`unknown`),raw:t};if(!_x(r))throw new ex(`Node ${n} has an invalid name.`);let i=fx(Kb[t.kind].params,t.params,r);if(typeof t.color!=`string`||!nx.test(t.color))throw new ex(`Node ${r} has an invalid colour.`);for(let e of[`hidden`,`frozen`])if(t[e]!==void 0&&typeof t[e]!=`boolean`)throw new ex(`Node ${r} has an invalid ${e} flag.`);return{type:`primitive`,id:n,name:r,kind:t.kind,params:i.params,transform:vx(t.transform,r),color:Number.parseInt(t.color.slice(1),16),hidden:t.hidden===!0,frozen:t.frozen===!0,modifiers:px(t.modifiers,r),extraParams:i.extra,extra:Object.fromEntries(Object.entries(t).filter(([e])=>!rx.has(e)))}}function fx(e,t,n){let r=t===void 0?{}:t;if(typeof r!=`object`||!r||Array.isArray(r))throw new ex(`${n} has malformed parameters.`);try{return _u(e,r)}catch(e){throw new ex(`${n}: ${e instanceof su?e.message:`invalid parameters.`}`)}}function px(e,t){if(e===void 0)return[];if(!Array.isArray(e)||e.length>64)throw new ex(`Node ${t} has a malformed modifier stack.`);let n=e.map(e=>{if(typeof e!=`object`||!e||Array.isArray(e))throw new ex(`Node ${t} has a malformed modifier.`);let n=e;if(typeof n.id!=`string`||!tx.test(n.id))throw new ex(`A modifier on ${t} has no valid id.`);if(!nd(n.kind))return{type:`foreign`,id:n.id,kind:String(n.kind??`unknown`),raw:n};if(n.enabled!==void 0&&typeof n.enabled!=`boolean`)throw new ex(`A modifier on ${t} has an invalid enabled flag.`);let r=fx(td[n.kind].params,n.params,`${td[n.kind].label} on ${t}`);return{type:`modifier`,id:n.id,kind:n.kind,enabled:n.enabled!==!1,params:r.params,extraParams:r.extra,extra:Object.fromEntries(Object.entries(n).filter(([e])=>!ix.has(e)))}});if(new Set(n.map(e=>e.id)).size!==n.length)throw new ex(`Two modifiers on ${t} share an id.`);return n}function mx(e){return e.type===`foreign`?{...e.raw}:{...e.extra,id:e.id,kind:e.kind,enabled:e.enabled,params:{...e.extraParams,...e.params}}}function hx(e){let t=0;for(let n of e){let e=/^m(\d+)$/.exec(n.id);e&&(t=Math.max(t,Number(e[1])))}return`m${t+1}`}function gx(e){return e.type===`foreign`?{...e.raw}:{...e.extra,id:e.id,name:e.name,kind:e.kind,params:{...e.extraParams,...e.params},transform:{position:[...e.transform.position],rotation:[...e.transform.rotation],scale:[...e.transform.scale]},color:`#${e.color.toString(16).padStart(6,`0`)}`,hidden:e.hidden,frozen:e.frozen,...e.modifiers.length?{modifiers:e.modifiers.map(mx)}:{}}}function _x(e){return e.trim()!==``&&e.length<=120&&!/[\u0000-\u001f\u007f]/.test(e)}function vx(e,t){if(e===void 0)return $b;if(typeof e!=`object`||!e||Array.isArray(e))throw new ex(`Node ${t} has a malformed transform.`);let n=e,r=(e,r,i)=>{let a=n[e];if(a===void 0)return r;if(!Array.isArray(a)||a.length!==3||!a.every(e=>typeof e==`number`&&Number.isFinite(e)&&i(e)))throw new ex(`Node ${t} has an invalid ${e}.`);return[a[0],a[1],a[2]]};return{position:r(`position`,$b.position,e=>Math.abs(e)<=ax),rotation:r(`rotation`,$b.rotation,e=>Math.abs(e)<=1e6),scale:r(`scale`,$b.scale,e=>Math.abs(e)>=ox.min&&Math.abs(e)<=ox.max)}}function yx(e){let t=0;for(let n of e){let e=/^n(\d+)$/.exec(n.id);e&&(t=Math.max(t,Number(e[1])))}return`n${t+1}`}function bx(e,t){let n=0;for(let r of e){if(!r.name.startsWith(t))continue;let e=r.name.slice(t.length);/^\d+$/.test(e)&&(n=Math.max(n,Number(e)))}return`${t}${String(n+1).padStart(3,`0`)}`}var xx=`shumbark.scene`,Sx=[`generic`,`millimeters`,`centimeters`,`meters`,`inches`,`feet`],Cx={generic:`Generic units`,millimeters:`Millimeters`,centimeters:`Centimeters`,meters:`Meters`,inches:`Inches`,feet:`Feet`},wx={generic:``,millimeters:` mm`,centimeters:` cm`,meters:` m`,inches:` in`,feet:` ft`},Tx={min:.001,max:1e5},Ex={min:1,max:100},Dx=new Set([`format`,`version`,`name`,`units`,`grid`,`nodes`]),Ox=class extends Error{};function kx(){return{name:`Untitled`,units:`generic`,grid:{spacing:10,majorEvery:10},nodes:[],extra:{}}}function Ax(e){return Mx(e),{...e.extra,format:xx,version:1,name:e.name,units:e.units,grid:{spacing:e.grid.spacing,major_every:e.grid.majorEvery},nodes:e.nodes.map(gx)}}function jx(e){let t=Px(e,`The scene document`);if(t.format!==`shumbark.scene`)throw new Ox(`The file does not contain a Shumbark scene.`);if(!Number.isSafeInteger(t.version)||t.version<1)throw new Ox(`The scene version is malformed.`);if(t.version>1)throw new Ox(`The scene was written by a newer release (scene version ${String(t.version)}).`);let n=Px(t.grid,`The grid settings`);if(!Array.isArray(t.nodes)||t.nodes.length>1e5)throw new Ox(`The scene's node list is malformed.`);let r;try{r=t.nodes.map(dx)}catch(e){throw new Ox(e instanceof ex?e.message:`A scene node is malformed.`)}if(new Set(r.map(e=>e.id)).size!==r.length)throw new Ox(`Two scene nodes share an id.`);let i=Object.fromEntries(Object.entries(t).filter(([e])=>!Dx.has(e))),a={name:t.name,units:t.units,grid:{spacing:n.spacing,majorEvery:n.major_every},nodes:r,extra:i};return Mx(a),a}function Mx(e){let t=e.name;if(typeof t!=`string`||t.trim()===``||t.length>120||/[\u0000-\u001f\u007f]/.test(t))throw new Ox(`The scene name must be 1 to 120 printable characters.`);if(!Sx.includes(e.units))throw new Ox(`The scene units are not supported.`);let{spacing:n,majorEvery:r}=e.grid;if(typeof n!=`number`||!Number.isFinite(n)||n<Tx.min||n>Tx.max)throw new Ox(`The grid spacing must be between ${Tx.min} and ${Tx.max}.`);if(!Number.isSafeInteger(r)||r<Ex.min||r>Ex.max)throw new Ox(`Major grid lines must repeat every ${Ex.min} to ${Ex.max} lines.`)}function Nx(e,t){return`${Number(e.toPrecision(6))}${wx[t]}`}function Px(e,t){if(typeof e!=`object`||!e||Array.isArray(e))throw new Ox(`${t} is malformed.`);return e}function Fx(e){let t=()=>e.options.find(t=>t.value===e.value)??null;return B(qs,{class:`sb-choice`,get options(){return e.options},optionValue:`value`,optionTextValue:`label`,get value(){return t()},onChange:t=>{t&&t.value!==e.value&&e.onChange(t.value)},placement:`bottom-start`,gutter:4,sameWidth:!0,disallowEmptySelection:!0,itemComponent:e=>B(qs.Item,{get item(){return e.item},class:`br-menu-item`,get"data-value"(){return e.item.rawValue.value},get children(){return[B(qs.ItemLabel,{get children(){return e.item.rawValue.label}}),B(qs.ItemIndicator,{get children(){return B(tr,{name:`check`})}})]}}),get children(){return[B(qs.Trigger,{class:`br-select sb-choice-trigger`,get"aria-label"(){return e.label},get children(){return[B(qs.Value,{children:e=>e.selectedOption()?.label}),B(qs.Icon,{get children(){return B(tr,{name:`chevron`})}})]}}),B(qs.Portal,{get children(){return B(qs.Content,{class:`br-popup br-select-popup`,get children(){return B(qs.Listbox,{class:`br-listbox`})}})}})]}})}var Ix=U(`<p class=sb-form-error role=alert>`),Lx=U(`<form class=sb-form><div class=sb-field><span class=br-label id=sb-units-label>Units</span></div><label class=sb-field><span class=br-label>Grid spacing</span><input class=br-input type=number inputmode=decimal step=any></label><label class=sb-field><span class=br-label>Major line every</span><input class=br-input type=number inputmode=numeric step=1></label><button type=submit hidden>`);function Rx(e){let[t,n]=w(e.initial.name),[r,i]=w(e.initial.units),[a,o]=w(String(e.initial.grid.spacing)),[s,c]=w(String(e.initial.grid.majorEvery)),[l,u]=w(),d=()=>{let n={name:t().trim(),units:r(),grid:{spacing:Number(a()),majorEvery:Number(s())}};try{Mx(n)}catch(e){u(e instanceof Ox?e.message:`These settings are not valid.`);return}e.onApply(n)};return B(kl,{title:`Scene Settings`,size:`small`,get onClose(){return e.onClose},get footer(){return[B(Zn,{variant:`secondary`,onClick:()=>e.onClose(),children:`Cancel`}),B(Zn,{variant:`primary`,onClick:d,children:`Apply`})]},get children(){var e=Lx(),u=e.firstChild;u.firstChild;var f=u.nextSibling,p=f.firstChild.nextSibling,m=f.nextSibling,h=m.firstChild.nextSibling,g=m.nextSibling;return e.addEventListener(`submit`,e=>{e.preventDefault(),d()}),W(e,B(js,{class:`br-field`,get value(){return t()},onChange:n,get children(){return[B(js.Label,{class:`br-label`,children:`Scene name`}),B(js.Input,{class:`br-input`,maxLength:120})]}}),u),W(u,B(Fx,{label:`Units`,get value(){return r()},onChange:e=>i(e),get options(){return Sx.map(e=>({value:e,label:Cx[e]}))}}),null),p.$$input=e=>o(e.currentTarget.value),h.$$input=e=>c(e.currentTarget.value),W(e,B(Ie,{get when(){return l()},get children(){var e=Ix();return W(e,l),e}}),g),E(e=>{var t=Tx.min,n=Tx.max,r=Ex.min,i=Ex.max;return t!==e.e&&Qe(p,`min`,e.e=t),n!==e.t&&Qe(p,`max`,e.t=n),r!==e.a&&Qe(h,`min`,e.a=r),i!==e.o&&Qe(h,`max`,e.o=i),e},{e:void 0,t:void 0,a:void 0,o:void 0}),E(()=>p.value=a()),E(()=>h.value=s()),e}})}Ze([`input`]);var zx=U(`<p class=sb-dialog-note>Showing 2000 of <!> objects; type to narrow the list.`),Bx=U(`<div class=sb-form><input class=br-input type=search aria-label="Filter by name"placeholder="Filter by name"><ul class=sb-name-list aria-label=Objects></ul><div class=sb-name-actions>`),Vx=U(`<li class=sb-panel-note>No objects match.`),Hx=U(`<li><label class=sb-check><input type=checkbox><span class=sb-name-entry></span><span class=sb-name-kind>`),Ux=2e3;function Wx(e){let[t,n]=w(``),[r,i]=w(new Set(e.selected)),a=[...e.entries].sort((e,t)=>e.name.localeCompare(t.name,void 0,{numeric:!0,sensitivity:`base`})),o=O(()=>{let e=t().trim().toLocaleLowerCase();return e?a.filter(t=>t.name.toLocaleLowerCase().includes(e)):a}),s=e=>i(t=>{let n=new Set(t);return e(n),n}),c=(e,t)=>{e.has(t)?e.delete(t):e.add(t)};return B(kl,{title:`Select Objects`,size:`small`,get onClose(){return e.onClose},get footer(){return[B(Zn,{variant:`secondary`,onClick:()=>e.onClose(),children:`Cancel`}),B(Zn,{variant:`primary`,onClick:()=>e.onSelect(a.filter(e=>r().has(e.id)).map(e=>e.id)),children:`Select`})]},get children(){var e=Bx(),i=e.firstChild,a=i.nextSibling,l=a.nextSibling;return i.$$input=e=>n(e.currentTarget.value),W(a,B(Fe,{get each(){return o().slice(0,Ux)},get fallback(){return Vx()},children:e=>(()=>{var t=Hx(),n=t.firstChild.firstChild,i=n.nextSibling,a=i.nextSibling;return n.addEventListener(`change`,()=>s(t=>c(t,e.id))),W(i,()=>e.name),W(a,()=>e.kind),E(()=>n.checked=r().has(e.id)),t})()})),W(e,B(Ie,{get when(){return o().length>Ux},get children(){var e=zx(),t=e.firstChild.nextSibling;return t.nextSibling,W(e,()=>o().length,t),e}}),l),W(l,B(Zn,{variant:`quiet`,size:`small`,onClick:()=>s(e=>{for(let t of o())e.add(t.id)}),children:`All`}),null),W(l,B(Zn,{variant:`quiet`,size:`small`,onClick:()=>s(e=>{for(let t of o())e.delete(t.id)}),children:`None`}),null),W(l,B(Zn,{variant:`quiet`,size:`small`,onClick:()=>s(e=>{for(let t of o())c(e,t.id)}),children:`Invert`}),null),E(()=>i.value=t()),e}})}Ze([`input`]);function Gx(e,t){let{name:n,units:r,grid:i}=t;return n===e.name&&r===e.units&&i.spacing===e.grid.spacing&&i.majorEvery===e.grid.majorEvery?e:{...e,name:n,units:r,grid:i}}function Kx(e,t){return{...e,nodes:[...e.nodes,t]}}function qx(e,t){return e.nodes.some(e=>t.has(e.id))?{...e,nodes:e.nodes.filter(e=>!t.has(e.id))}:e}function Jx(e,t,n){let r=!1,i=e.nodes.map(e=>{if(e.id!==t||e.type!==`primitive`)return e;let i=n(e);return i!==e&&(r=!0),i});return r?{...e,nodes:i}:e}function Yx(e,t,n,r){return Jx(e,t,e=>e.params[n]===r?e:{...e,params:{...e.params,[n]:r}})}function Xx(e,t,n){return Jx(e,t,e=>e.name===n?e:{...e,name:n})}function Zx(e,t,n){return Jx(e,t,e=>e.color===n?e:{...e,color:n})}function Qx(e,t,n){return Jx(e,t,e=>({...e,transform:n}))}function $x(e,t,n){if(t.length===0)return e;let r=new Set(t),i=!1,a=e.nodes.map(e=>{if(e.type!==`primitive`||!r.has(e.id))return e;let t=n(e);return t!==e&&(i=!0),t});return i?{...e,nodes:a}:e}function eS(e,t,n){return n.every(e=>e===0)?e:$x(e,t,e=>{let[t,r,i]=e.transform.position,a=[cx(t+n[0]),cx(r+n[1]),cx(i+n[2])];return{...e,transform:{...e.transform,position:a}}})}function tS(e,t,n,r){return $x(e,t,e=>e[n]===r?e:{...e,[n]:r})}function nS(e,t){let n=new Set(t),r=[...e.nodes],i=[];for(let t of e.nodes){if(t.type!==`primitive`||!n.has(t.id))continue;let e=yx(r);r.push({...t,id:e,name:bx(r,t.name.replace(/\d+$/,``))}),i.push(e)}return i.length?{scene:{...e,nodes:r},ids:i}:{scene:e,ids:[]}}function rS(e,t){let n=t===void 0?void 0:e.nodes.find(e=>e.id===t);return n?.type===`primitive`?n:void 0}var iS=`SHUMBARK`,aS=/^[A-Z0-9]{4}$/,oS=class extends Error{},sS=e=>(8-e%8)%8;function cS(e,t=0){if(e.length>4096)throw new oS(`The scene has too many chunks.`);let n=new Uint8Array(32),r=new DataView(n.buffer);n.set(new TextEncoder().encode(iS),0),r.setUint16(8,1,!0),r.setUint16(10,t,!0),r.setUint32(16,e.length,!0);let i=[n];for(let t of e){if(!aS.test(t.id))throw new oS(`Invalid chunk id ${JSON.stringify(t.id)}.`);if(t.sha256.byteLength!==32)throw new oS(`A chunk digest must be 32 bytes.`);let e=new Uint8Array(56),n=new DataView(e.buffer);e.set(new TextEncoder().encode(t.id),0),n.setUint32(4,t.flags>>>0,!0),n.setBigUint64(8,BigInt(t.stored.size),!0),n.setBigUint64(16,BigInt(t.rawLength),!0),e.set(t.sha256,24),i.push(e,t.stored,new Uint8Array(sS(t.stored.size)))}return new Blob(i,{type:`application/octet-stream`})}async function lS(e){if(e.size<32)throw new oS(`This is not a Shumbark scene file (it is too short).`);let t=new Uint8Array(await e.slice(0,32).arrayBuffer()),n=new DataView(t.buffer);if(new TextDecoder().decode(t.subarray(0,8))!==`SHUMBARK`)throw new oS(`This is not a Shumbark scene file.`);let r=n.getUint16(8,!0),i=n.getUint16(10,!0);if(r!==1)throw new oS(`This file uses scene format ${r}, which this release cannot read.`);if(n.getUint32(12,!0)!==0)throw new oS(`This file uses header features this release cannot read.`);let a=n.getUint32(16,!0);if(a>4096)throw new oS(`This file declares too many chunks.`);let o=[],s=32;for(let t=0;t<a;t+=1){if(s+56>e.size)throw new oS(`The file ends inside a chunk header.`);let t=new Uint8Array(await e.slice(s,s+56).arrayBuffer()),n=new DataView(t.buffer),r=String.fromCharCode(...t.subarray(0,4));if(!aS.test(r))throw new oS(`The file contains a malformed chunk id.`);let i=n.getUint32(4,!0),a=dS(n.getBigUint64(8,!0)),c=dS(n.getBigUint64(16,!0)),l=s+56,u=l+a;if(u>e.size)throw new oS(`The file ends inside chunk ${r}.`);o.push({id:r,flags:i,rawLength:c,sha256:t.slice(24,56),stored:e.slice(l,u)}),s=u+sS(a)}if(s!==e.size)throw new oS(`The file has unexpected data after its last chunk.`);return{major:r,minor:i,chunks:o}}function uS(e){return(e.flags&-8)!=0}function dS(e){if(e>BigInt(2**53-1))throw new oS(`The file declares an impossible chunk length.`);return Number(e)}var fS=`SCNE`,pS=`application/vnd.branespace.shumbark`,mS=`.shumbark`,hS=64*1024*1024,gS=class extends Error{};async function _S(e,t,n){let r=new TextEncoder().encode(JSON.stringify(Ax(e)));if(r.byteLength>67108864)throw new gS(`The scene is too large to save.`);let i=await n.run(`payload.encode`,{raw:r,compress:!0});return cS([{id:fS,flags:i.flags,rawLength:i.rawLength,sha256:i.sha256,stored:new Blob([i.stored])},...t])}async function vS(e,t){try{let n=await lS(e),r=n.chunks.filter(e=>e.id===fS);if(r.length!==1)throw new gS(`The file must contain exactly one scene.`);let i=[],a=0;for(let e of n.chunks)if(e.id!==`SCNE`){if(!(e.flags&2))throw new gS(`The file needs a newer release of Shumbark Studio 3D (it contains ${e.id} data).`);e.flags&4?i.push(e):a+=1}let o=r[0];if(uS(o))throw new gS(`The scene uses storage features this release cannot read.`);let s=new Uint8Array(await o.stored.arrayBuffer()),c=await t.run(`payload.decode`,{stored:s,flags:o.flags,rawLength:o.rawLength,sha256:o.sha256.slice(),maxRawLength:hS}),l;try{l=JSON.parse(new TextDecoder(`utf-8`,{fatal:!0}).decode(c))}catch{throw new gS(`The scene data is not valid text.`)}return{scene:jx(l),preserved:i,dropped:a}}catch(e){throw e instanceof gS?e:e instanceof oS||e instanceof Pl||e instanceof Ox?new gS(e.message):new gS(`The file could not be read${e instanceof Error&&e.message?`: ${e.message}`:`.`}`)}}function yS(e,t){return t&&t.toLowerCase().endsWith(`.shumbark`)?t:`${((t?t.replace(/\.[^.]*$/,``):e).replace(/[\\/:*?"<>|\u0000-\u001f]/g,``).trim()||`scene`).slice(0,120)}${mS}`}var bS=class{limit;#e=[];#t=[];#n;#r=1;constructor(e,t=200){this.limit=t,this.#n={id:0,label:``,value:e}}get value(){return this.#n.value}get id(){return this.#n.id}get undoLabel(){return this.#e.length?this.#n.label:void 0}get redoLabel(){return this.#t.at(-1)?.label}push(e,t){return t===this.#n.value?!1:(this.#e.push(this.#n),this.#e.length>this.limit&&this.#e.shift(),this.#n={id:this.#r++,label:e,value:t},this.#t=[],!0)}undo(){let e=this.#e.pop();return e?(this.#t.push(this.#n),this.#n=e,!0):!1}redo(){let e=this.#t.pop();return e?(this.#e.push(this.#n),this.#n=e,!0):!1}replace(e){this.#n={...this.#n,value:e}}reset(e){this.#e=[],this.#t=[],this.#n={id:this.#r++,label:``,value:e}}},xS=class{compute;scene;selection;fileName;busy;status;lastWrite;holding;#e;#t;#n;#r;#i;#a;#o;#s;#c;#l=new bS({scene:kx(),selection:[]});#u=this.#l.id;#d;#f;#p=[];#m;#h;dirty=()=>{this.#s();let e=this.#d;return this.#l.id!==this.#u||e!==void 0&&this.scene()!==e.base.scene};undoLabel=()=>(this.#s(),this.#d?.label??this.#l.undoLabel);redoLabel=()=>(this.#s(),this.#d?void 0:this.#l.redoLabel);constructor(e,t){this.compute=e,this.#m=t,[this.scene,this.#e]=w(this.#l.value.scene),[this.selection,this.#t]=w([],{equals:CS}),[this.fileName,this.#n]=w(),[this.busy,this.#r]=w(),[this.status,this.#i]=w(`Ready.`,{equals:!1}),[this.lastWrite,this.#a]=w(),[this.holding,this.#o]=w(!1),[this.#s,this.#c]=w(0)}connect(e){this.#m=e,this.#i(e?`Ready.`:`Files are available only when Branespace opens the Studio.`)}can(e){return this.#m?.fileAccess.includes(e)??!1}apply(e,t,n){return this.#y(!0),this.#b(e,t(this.#l.value.scene),n??this.selection())}gesture(e,t){this.#y(!0);let n={label:e,base:this.#l.value};this.#d=n,t&&this.#t(t),this.#w();let r=()=>this.#d===n;return{update:e=>{r()&&this.#e(e(n.base.scene))},commit:()=>{r()&&this.#y(!0)},cancel:()=>{r()&&this.#y(!1)}}}select(e){let t=SS(this.scene(),e);this.#t(t),this.#d||this.#l.replace({scene:this.#l.value.scene,selection:t})}hold(){this.#y(!0),this.#h=this.#l.value.scene,this.#o(!0),this.#i(`Held the scene. Fetch brings this state back.`)}fetchHeld(){let e=this.#h;if(!e)return!1;let t=this.apply(`Fetch`,()=>e,[]);return this.#i(t?`Fetched the held scene.`:`The scene is already as it was held.`),t}undo(){if(this.#d)return this.#y(!1),!0;let e=this.#l.undoLabel;return this.#l.undo()?(this.#C(this.#l.value),this.#i(`Undone: ${e}.`),!0):!1}redo(){if(this.#d)return!1;let e=this.#l.redoLabel;return this.#l.redo()?(this.#C(this.#l.value),this.#i(`Redone: ${e}.`),!0):!1}newDocument(){this.busy()||(this.#v(),this.#p=[],this.#x(kx()),this.#n(void 0),this.#a(void 0),this.#i(`New scene.`))}async open(){let e=this.#_(`open`);if(!e)return!1;try{let t=await e.files.open();if(t.outcome!==`opened`)return this.#i(wS(t)),!1;let n;try{n=await vS(t.blob,this.compute)}catch(n){return t.target&&e.files.release(t.target).catch(()=>void 0),this.#i(`Could not open ${t.name}. ${ES(n)}`),!1}return this.#f&&this.#f!==t.target&&this.#v(),this.#f=t.target,this.#p=n.preserved,this.#x(n.scene),this.#n(t.name),this.#a(void 0),this.#i(n.dropped>0?`Opened ${t.name}. ${n.dropped} part${n.dropped===1?``:`s`} from a newer release will not be saved again.`:`Opened ${t.name}.`),!0}catch(e){return this.#i(`The file could not be opened. ${ES(e)}`),!1}finally{this.#r(void 0)}}save(){return this.#g(this.#f?`save`:`save_as`)}saveAs(){return this.#g(`save_as`)}async exportDescription(){let e=this.#_(`export`);if(!e)return;let t=this.#l.value.scene;try{let n=yS(t.name,this.fileName()).replace(/\.shumbark$/i,`.scene.json`),r=new Blob([JSON.stringify(Ax(t),null,2),`
`],{type:`application/json`}),i=await e.files.export({name:n,mediaType:`application/json`,blob:r});this.#i(TS(`export`,i,n,!1))}catch(e){this.#i(`The export could not start. ${ES(e)}`)}finally{this.#r(void 0)}}async#g(e){let t=this.#_(e);if(!t)return;let n=this.#l.id,r=this.#l.value.scene,i=e===`save`?this.#f:void 0,a=this.fileName()!==void 0,o=yS(r.name,this.fileName());try{let s=await _S(r,this.#p,this.compute),c=await t.files.save({name:o,mediaType:pS,blob:s,...i?{target:i}:{}});c.outcome===`saved`?(c.target!==void 0&&c.target!==this.#f&&(this.#v(),this.#f=c.target),this.#n(c.name),this.#a({kind:`saved`,name:c.name}),this.#S(n)):c.outcome===`download_started`&&(this.#a({kind:`downloaded`,name:o}),this.#S(n)),this.#i(TS(e,c,c.outcome===`saved`?c.name:o,a))}catch(e){this.#i(`The save could not start. ${ES(e)}`)}finally{this.#r(void 0)}}#_(e){if(this.busy())return;let t=e===`save_as`?`save`:e;if(!this.#m||!this.can(t)){this.#i(`Files are available only when Branespace opens the Studio.`);return}return this.#r(e),this.#i(e===`open`?`Choose a scene in the Branespace dialog…`:`Confirm in the Branespace dialog…`),this.#m}#v(){let e=this.#f;this.#f=void 0,e&&this.#m&&this.#m.files.release(e).catch(()=>void 0)}#y(e){let t=this.#d;t&&(this.#d=void 0,e?this.#b(t.label,this.scene(),this.selection()):this.#C(t.base))}#b(e,t,n){let r={scene:t,selection:SS(t,n)},i=t!==this.#l.value.scene;return i?this.#l.push(e,r):this.#l.replace(r),this.#C(r),i}#x(e){this.#d=void 0,this.#h=void 0,this.#o(!1),this.#l.reset({scene:e,selection:[]}),this.#S(this.#l.id),this.#C(this.#l.value)}#S(e){this.#u=e,this.#w()}#C(e){this.#e(e.scene),this.#t(e.selection),this.#w()}#w(){this.#c(e=>e+1)}};function SS(e,t){if(t.length===0)return t;let n=new Set;for(let t of e.nodes)t.type===`primitive`&&!t.hidden&&!t.frozen&&n.add(t.id);return t.filter(e=>n.delete(e))}function CS(e,t){return e.length===t.length&&e.every((e,n)=>e===t[n])}function wS(e){switch(e.outcome){case`cancelled`:return`Open cancelled.`;case`refused`:return`Branespace did not open the file.`;default:return`The file could not be opened.`}}function TS(e,t,n,r){let i=e===`export`?`export`:`save`;switch(t.outcome){case`saved`:return e===`export`?`Exported ${n}.`:`Saved ${n}.`;case`download_started`:return e===`export`?`Downloaded the export ${n}.`:r?`Downloaded a copy as ${n}. The opened file is unchanged.`:`Downloaded a copy as ${n}.`;case`cancelled`:return e===`export`?`Export cancelled.`:`Save cancelled. Your changes are still here.`;case`refused`:return`Branespace refused the ${i}. Your changes are still here.`;case`outcome_unknown`:return`It is not known whether ${n} was written. Check the file before trying again.`;default:return`The ${i} did not complete.`}}function ES(e){return e instanceof Error&&e.message?e.message:`Something went wrong.`}function DS(e){if(!e||typeof e!=`object`||Array.isArray(e))throw TypeError(`Invalid appearance.`);let t=e;if(Object.keys(t).sort().join()!==`density,glass,motion,roundness,schema_version,skin`||t.schema_version!==1||typeof t.skin!=`string`||![`lunar`,`pearl`,`eclipse`].includes(t.skin)||typeof t.density!=`string`||![`compact`,`comfortable`].includes(t.density)||typeof t.motion!=`string`||![`system`,`reduced`].includes(t.motion)||typeof t.glass!=`boolean`||typeof t.roundness!=`number`||!Number.isFinite(t.roundness)||t.roundness<20||t.roundness>140)throw TypeError(`Invalid appearance.`);return t}function OS(){Ns(document.documentElement,{...Ms,skin:window.matchMedia?.(`(prefers-color-scheme: light)`).matches?`pearl`:`lunar`})}async function kS(e){if(OS(),!e)return()=>void 0;try{return await e.subscribeAppearance(e=>{try{Ns(document.documentElement,DS(e))}catch{}})}catch{return()=>void 0}}var AS=`compute.worker`;function jS(){let e=globalThis.braneView;return typeof e==`object`&&e?e:void 0}async function MS(e,t=15e3){if(!e)return;let n,r=new Promise(e=>{n=setTimeout(()=>e(`timeout`),t)});try{return await Promise.race([e.ready.then(()=>`ready`),r])===`ready`?e:void 0}catch{return}finally{clearTimeout(n)}}var NS=new Map,PS=256*1024*1024,FS=0,IS=new Map,LS=`A modifier from a newer release; it is kept in the file but not applied.`;function RS(e){let t=Qb(e.kind,e.params);if(e.modifiers.length===0)return{mesh:t,notes:IS};let n=NS.get(e.id),r=0;if(n&&n.params===e.params)for(;r<e.modifiers.length&&r<n.entries.length&&n.entries[r]===e.modifiers[r];)r+=1;let i=n?n.meshes.slice(0,r):[],a=n?n.notes.slice(0,r):[],o=r>0?i[r-1]:t;for(let t=r;t<e.modifiers.length;t+=1){let n=e.modifiers[t],r;n.type===`foreign`?r=LS:n.enabled&&({mesh:o,note:r}=td[n.kind].apply(o,n.params)),i.push(o),a.push(r)}BS(e.id,{params:e.params,entries:e.modifiers,meshes:i,notes:a,bytes:VS(t,i)});let s=new Map;return e.modifiers.forEach((e,t)=>{a[t]&&s.set(e.id,a[t])}),{mesh:o,notes:s}}var zS=e=>RS(e).mesh;function BS(e,t){let n=NS.get(e);n&&(NS.delete(e),FS-=n.bytes),NS.set(e,t),FS+=t.bytes;for(let[t,n]of NS){if(FS<=PS||t===e)break;NS.delete(t),FS-=n.bytes}}function VS(e,t){let n=0,r=e;for(let e of t)e!==r&&(e.positions!==r.positions&&(n+=e.positions.byteLength),e.faceVertices!==r.faceVertices&&(n+=e.faceVertices.byteLength+e.faceStarts.byteLength+e.smoothing.byteLength)),r=e;return n}function HS(e,t,n,r){let i;return{scene:Jx(e,t,e=>{if(e.modifiers.length>=64)return e;i=hx(e.modifiers);let t={type:`modifier`,id:i,kind:n,enabled:!0,params:vu(td[n].params),extraParams:{},extra:{}},a=[...e.modifiers];return a.splice(Math.min(a.length,Math.max(0,r??a.length)),0,t),{...e,modifiers:a}}),modifierId:i}}function US(e,t,n){return Jx(e,t,e=>e.modifiers.some(e=>e.id===n)?{...e,modifiers:e.modifiers.filter(e=>e.id!==n)}:e)}function WS(e,t,n,r){return Jx(e,t,e=>{let t=e.modifiers.findIndex(e=>e.id===n),i=t+r;if(t<0||i<0||i>=e.modifiers.length)return e;let a=[...e.modifiers];return[a[t],a[i]]=[a[i],a[t]],{...e,modifiers:a}})}function GS(e,t,n,r){return Jx(e,t,e=>{let t=!1,i=e.modifiers.map(e=>{if(e.id!==n||e.type!==`modifier`)return e;let i=r(e);return i!==e&&(t=!0),i});return t?{...e,modifiers:i}:e})}var KS=(e,t,n,r,i)=>GS(e,t,n,e=>e.params[r]===i?e:{...e,params:{...e.params,[r]:i}}),qS=(e,t,n,r)=>GS(e,t,n,e=>e.enabled===r?e:{...e,enabled:r}),JS=U(`<div class=sb-spinner><label class=sb-spinner-label><span></span><input class="br-input sb-spinner-input"type=text inputmode=decimal role=spinbutton></label><span class=sb-spinner-arrows aria-hidden=true title="Click to step, drag to change, right-click to reset"><span class=sb-spinner-up></span><span class=sb-spinner-down>`),YS=2,XS=(e,t)=>String(t?Math.round(e):Number(e.toPrecision(6))),ZS=e=>e.ctrlKey?10:e.altKey?.1:1;function QS(e){let[t,n]=w(XS(e.value,e.integer)),r=!1,i;D(M(()=>e.value,t=>{r||n(XS(t,e.integer))}));let a=t=>Math.min(e.max,Math.max(e.min,e.integer?Math.round(t):t)),o=t=>{let n=a(t);n!==e.value&&e.onCommit(n)},s=()=>{r=!1;let i=t().trim(),a=Number(i);n(XS(e.value,e.integer)),i!==``&&Number.isFinite(a)&&o(a)},c=t=>{let n=i;i=void 0,window.removeEventListener(`keydown`,l,!0),n?.dragging&&e.onDrag?.({phase:`end`,keep:t})},l=e=>{e.key===`Escape`&&(e.preventDefault(),e.stopPropagation(),c(!1))};P(()=>c(!1));let u=t=>{if(e.disabled)return;if(t.button===2)return t.preventDefault(),o(a(e.reset??0));if(t.button!==0)return;t.preventDefault();let n=t.currentTarget.getBoundingClientRect();i={pointerId:t.pointerId,y:t.clientY,start:e.value,direction:t.clientY<n.top+n.height/2?1:-1,dragging:!1},t.currentTarget.setPointerCapture?.(t.pointerId),window.addEventListener(`keydown`,l,!0)},d=t=>{if(!i||t.pointerId!==i.pointerId)return;if(i.dragging&&t.buttons&2)return c(!1);let n=i.y-t.clientY;if(!i.dragging){if(Math.abs(n)<YS)return;i.dragging=!0,e.onDrag?.({phase:`start`})}let r=e.integer?.25:e.rate,s=a(i.start+n*r*ZS(t));e.onDrag?e.onDrag({phase:`move`,value:s}):o(s)},f=t=>{if(!i||t.pointerId!==i.pointerId)return;let{dragging:n,direction:r}=i;if(n)return c(!0);c(!1),o(e.value+r*(e.integer?1:e.rate*ZS(t)))};return(()=>{var i=JS(),a=i.firstChild,l=a.firstChild,p=l.nextSibling,m=a.nextSibling;return W(l,()=>e.label),p.$$keydown=t=>{t.key===`Enter`?(t.preventDefault(),s(),r=!0):t.key===`Escape`?(n(XS(e.value,e.integer)),t.currentTarget.blur()):(t.key===`ArrowUp`||t.key===`ArrowDown`)&&(t.preventDefault(),o(e.value+(t.key===`ArrowUp`?1:-1)*(e.integer?1:e.rate*ZS(t))))},p.addEventListener(`blur`,s),p.$$input=e=>n(e.currentTarget.value),p.addEventListener(`focus`,()=>{r=!0}),m.$$contextmenu=e=>e.preventDefault(),m.addEventListener(`pointercancel`,()=>c(!1)),m.$$pointerup=f,m.$$pointermove=d,m.$$pointerdown=u,E(t=>{var n=e.disabled?``:void 0,r=e.disabled,a=e.value,o=e.min,s=e.max;return n!==t.e&&Qe(i,`data-disabled`,t.e=n),r!==t.t&&(p.disabled=t.t=r),a!==t.a&&Qe(p,`aria-valuenow`,t.a=a),o!==t.o&&Qe(p,`aria-valuemin`,t.o=o),s!==t.i&&Qe(p,`aria-valuemax`,t.i=s),t},{e:void 0,t:void 0,a:void 0,o:void 0,i:void 0}),E(()=>p.value=t()),i})()}Ze([`input`,`keydown`,`pointerdown`,`pointermove`,`pointerup`,`contextmenu`]);var $S=U(`<div class=sb-parameters>`),eC=U(`<label class=sb-check><input type=checkbox><span>`),tC=U(`<div class=sb-choice-row><span class=sb-choice-label>:</span><div class=sb-choice-buttons role=group>`),nC=U(`<button type=button class=sb-choice-button>`);function rC(e,t){return e.type===`length`?t:e.type===`angle`?1:((e.max??1)-(e.min??0))/200}function iC(e){let t=(t,n)=>{let r=e.change;r&&e.session.apply(`Change ${t.label}`,e=>r(e,t.key,n)),e.remember?.(t.key,n)},n=t=>{let n,r,i;return a=>{a.phase===`start`?(r=e.change,i=void 0,n=r?e.session.gesture(`Change ${t.label}`):void 0):a.phase===`move`?(i=a.value,n&&r?n.update(e=>r(e,t.key,a.value)):e.remember?.(t.key,a.value)):(a.keep?(n?.commit(),i!==void 0&&e.remember?.(t.key,i)):n?.cancel(),n=void 0)}};return(()=>{var r=$S();return W(r,B(Fe,{get each(){return e.specs},children:r=>r.type===`boolean`?(()=>{var n=eC(),i=n.firstChild,a=i.nextSibling;return i.addEventListener(`change`,e=>t(r,e.currentTarget.checked)),W(a,()=>r.label),E(()=>i.checked=e.values[r.key]===!0),n})():r.type===`choice`?(()=>{var n=tC(),i=n.firstChild,a=i.firstChild,o=i.nextSibling;return W(i,()=>r.label,a),W(o,B(Fe,{get each(){return r.options},children:([n,i])=>(()=>{var a=nC();return a.$$click=()=>{e.values[r.key]!==n&&t(r,n)},W(a,i),E(()=>Qe(a,`aria-pressed`,e.values[r.key]===n)),a})()})),E(()=>Qe(o,`aria-label`,r.label)),n})():B(QS,{get label(){return`${r.label}:`},get value(){return Number(e.values[r.key]??r.default)},get min(){return r.min??-1/0},get max(){return r.max??1/0},get integer(){return r.type===`integer`},get rate(){return rC(r,e.lengthRate)},onCommit:e=>t(r,e),onDrag:n(r)})})),r})()}Ze([`click`]);var aC=U(`<div class=sb-rollout-body>`),oC=U(`<section class=sb-rollout><button type=button class=sb-rollout-header><span class=sb-rollout-sign aria-hidden=true>`);function sC(e){let[t,n]=w(!0);return(()=>{var r=oC(),i=r.firstChild,a=i.firstChild;return i.$$click=()=>n(!t()),W(a,()=>t()?`−`:`+`),W(i,()=>e.title,null),W(r,B(Ie,{get when(){return t()},get children(){var t=aC();return W(t,()=>e.children),t}}),null),E(()=>Qe(i,`aria-expanded`,t())),r})()}Ze([`click`]);var cC=U(`<div class=sb-object-types role=group aria-label="Add a modifier">`),lC=U(`<ul class=sb-stack aria-label="Modifier stack, top first"><li class=sb-stack-row><span class=sb-stack-check aria-hidden=true></span><button type=button class=sb-stack-entry>`),uC=U(`<div class=sb-stack-actions>`),dC=U(`<p class=sb-panel-note>`),fC=U(`<li class=sb-stack-row><button type=button class=sb-stack-entry>`),pC=U(`<span class=sb-stack-check aria-hidden=true>`),mC=U(`<input type=checkbox class=sb-stack-check>`),hC=`base`,gC=e=>e.type===`modifier`?td[e.kind].label:`Unknown: ${e.kind}`;function _C(e){let[t,n]=w(new Map),r=()=>{let{node:n}=e,r=t().get(n.id);return r===hC||n.modifiers.some(e=>e.id===r)?r:n.modifiers.at(-1)?.id??hC},i=r=>n(new Map(t()).set(e.node.id,r)),a=()=>e.node.modifiers.find(e=>e.id===r()),o=()=>{let e=a();return e?.type===`modifier`?e:void 0},s=()=>{let t=a();return t?RS(e.node).notes.get(t.id):void 0},c=()=>e.node.modifiers.findIndex(e=>e.id===r()),l=t=>{let{node:n,session:a}=e,o=r()===hC?0:c()+1,{modifierId:s}=HS(a.scene(),n.id,t,o);s&&(a.apply(`Add ${td[t].label}`,e=>HS(e,n.id,t,o).scene),i(s))},u=t=>{let n=a();n&&e.session.apply(`Move ${gC(n)} ${t>0?`Up`:`Down`}`,r=>WS(r,e.node.id,n.id,t))},d=()=>{let t=a();if(!t)return;let n=e.node.modifiers[c()-1]?.id??hC;e.session.apply(`Remove ${gC(t)}`,n=>US(n,e.node.id,t.id)),i(n)},f=(t,n)=>e.session.apply(`Turn ${td[t.kind].label} ${n?`On`:`Off`}`,r=>qS(r,e.node.id,t.id,n));return[B(sC,{title:`Modifiers`,get children(){var e=cC();return W(e,B(Fe,{each:Zu,children:e=>B(Zn,{variant:`secondary`,size:`small`,class:`sb-object-type`,get title(){return`Add ${td[e].label} above the current stack entry`},onClick:()=>l(e),get children(){return td[e].label}})})),e}}),B(sC,{title:`Modifier Stack`,get children(){return[(()=>{var t=lC(),n=t.firstChild,a=n.firstChild.nextSibling;return W(t,B(Fe,{get each(){return[...e.node.modifiers].reverse()},children:e=>(()=>{var t=fC(),n=t.firstChild;return W(t,B(Ie,{get when(){return e.type===`modifier`?e:void 0},get fallback(){return pC()},children:t=>(()=>{var n=mC();return n.addEventListener(`change`,e=>f(t(),e.currentTarget.checked)),E(()=>Qe(n,`aria-label`,`${gC(e)} on`)),E(()=>n.checked=t().enabled),n})()}),n),n.$$click=()=>i(e.id),W(n,()=>gC(e)),E(i=>{var a=r()===e.id?``:void 0,o=r()===e.id;return a!==i.e&&Qe(t,`data-current`,i.e=a),o!==i.t&&Qe(n,`aria-pressed`,i.t=o),i},{e:void 0,t:void 0}),t})()}),n),a.$$click=()=>i(hC),W(a,()=>Kb[e.node.kind].label),E(e=>{var t=r()===hC?``:void 0,i=r()===hC;return t!==e.e&&Qe(n,`data-current`,e.e=t),i!==e.t&&Qe(a,`aria-pressed`,e.t=i),e},{e:void 0,t:void 0}),t})(),(()=>{var t=uC();return W(t,B(Zn,{variant:`quiet`,size:`small`,get disabled(){return!a()||c()===e.node.modifiers.length-1},onClick:()=>u(1),children:`Up`}),null),W(t,B(Zn,{variant:`quiet`,size:`small`,get disabled(){return!a()||c()===0},onClick:()=>u(-1),children:`Down`}),null),W(t,B(Zn,{variant:`quiet`,size:`small`,get disabled(){return!a()},onClick:d,children:`Remove`}),null),t})(),B(Ie,{get when(){return s()},get children(){var e=dC();return W(e,s),e}})]}}),B(Ie,{get when(){return o()},get fallback(){return B(sC,{get title(){return`${Kb[e.node.kind].label} Parameters`},get children(){return B(iC,{get session(){return e.session},get specs(){return Kb[e.node.kind].params},get values(){return e.node.params},get lengthRate(){return e.lengthRate},change:(t,n,r)=>Yx(t,e.node.id,n,r)})}})},children:t=>B(sC,{get title(){return`${td[t().kind].label} Parameters`},get children(){return B(iC,{get session(){return e.session},get specs(){return td[t().kind].params},get values(){return t().params},get lengthRate(){return e.lengthRate},change:(n,r,i)=>KS(n,e.node.id,t().id,r,i)})}})})]}Ze([`click`]);var vC=U(`<div class=sb-transform>`),yC=U(`<p class=sb-transform-title>`),bC=[{part:`position`,title:`Position`,verb:`Move`,min:-ax,max:ax,reset:0,shown:1},{part:`rotation`,title:`Rotation (degrees)`,verb:`Rotate`,min:-1e6,max:1e6,reset:0,shown:1},{part:`scale`,title:`Scale (%)`,verb:`Scale`,min:ox.min*100,max:ox.max*100,reset:100,shown:100}],xC=[`X`,`Y`,`Z`];function SC(e){return(()=>{var t=vC();return W(t,B(Fe,{each:bC,children:t=>[(()=>{var e=yC();return W(e,()=>t.title),e})(),B(Fe,{each:xC,children:(n,r)=>{let i=n=>i=>{let a=rS(i,e.node.id);if(!a)return i;let o=[...a.transform[t.part]],s=sx(n/t.shown);return o[r()]===s?i:(o[r()]=s,Qx(i,a.id,{...a.transform,[t.part]:o}))},a=()=>`${t.verb} ${e.node.name}`,o;return B(QS,{label:`${n}:`,get value(){return e.node.transform[t.part][r()]*t.shown},get min(){return t.min},get max(){return t.max},get rate(){return qe(()=>t.part===`position`)()?e.lengthRate:1},get reset(){return t.reset},onCommit:t=>e.session.apply(a(),i(t)),onDrag:t=>{t.phase===`start`?o=e.session.gesture(a()):t.phase===`move`?o?.update(i(t.value)):(t.keep?o?.commit():o?.cancel(),o=void 0)}})}})]})),t})()}var CC=U(`<div class=sb-object-types role=group aria-label="Object Type">`),wC=U(`<p class=sb-panel-note> Objects Selected`),TC=U(`<aside class=sb-command-panel aria-label="Command Panel">`),EC=U(`<p class=sb-panel-note>Choose an object type, then drag in a viewport.`),DC=U(`<p class=sb-panel-note>Select an object to change it.`),OC=U(`<div class=sb-name-color><input class="br-input sb-name-input"type=text aria-label="Object name"maxlength=120><input class=sb-color type=color aria-label="Object color">`);function kC(e){let{session:t}=e,n=()=>{let e=t.selection();return e.length===1?rS(t.scene(),e[0]):void 0},r=()=>{let t=n();return t&&t.id===e.lastCreated&&t.kind===e.creating?t:void 0};return(()=>{var i=TC();return W(i,B(vc,{class:`br-tabs sb-panel-tabs`,get value(){return e.tab},onChange:t=>e.onTab(t),get children(){return[B(vc.List,{class:`br-tab-list sb-panel-tab-list`,get children(){return[B(vc.Trigger,{class:`br-tab`,value:`create`,children:`Create`}),B(vc.Trigger,{class:`br-tab`,value:`modify`,children:`Modify`}),B(vc.Indicator,{class:`br-tab-indicator`})]}}),B(vc.Content,{class:`sb-panel-content`,value:`create`,get children(){return[B(sC,{title:`Object Type`,get children(){var t=CC();return W(t,B(Fe,{each:Wb,children:t=>B(Zn,{variant:`secondary`,size:`small`,class:`sb-object-type`,get"aria-pressed"(){return e.creating===t},get"data-active"(){return e.creating===t?``:void 0},onClick:()=>e.onCreate(e.creating===t?void 0:t),get children(){return Kb[t].label}})})),t}}),B(Ie,{get when(){return e.creating},get fallback(){return EC()},children:n=>[B(sC,{title:`Name and Color`,get children(){return B(AC,{session:t,get node(){return r()}})}}),B(sC,{title:`Parameters`,get children(){return B(iC,{session:t,get specs(){return Kb[n()].params},get lengthRate(){return e.lengthRate},get values(){return r()?.params??e.creationParams(n())},get change(){return r()?(e,t,n)=>Yx(e,r().id,t,n):void 0},remember:(t,r)=>e.onCreationParams(n(),{...e.creationParams(n()),[t]:r})})}})]})]}}),B(vc.Content,{class:`sb-panel-content`,value:`modify`,get children(){return B(Le,{get fallback(){return DC()},get children(){return[B(Re,{get when(){return n()},children:n=>[B(sC,{title:`Name and Color`,get children(){return B(AC,{session:t,get node(){return n()}})}}),B(_C,{session:t,get node(){return n()},get lengthRate(){return e.lengthRate}}),B(sC,{title:`Transform`,get children(){return B(SC,{session:t,get node(){return n()},get lengthRate(){return e.lengthRate}})}})]}),B(Re,{get when(){return t.selection().length>1},get children(){var e=wC(),n=e.firstChild;return W(e,()=>t.selection().length,n),e}})]}})}})]}})),i})()}function AC(e){let[t,n]=w(e.node?.name??``),r=!1;D(M(()=>e.node?.name,e=>{r||n(e??``)}));let i=()=>{r=!1;let i=e.node,a=t().trim();if(!i||a===i.name)return n(i?.name??``);if(!_x(a)){n(i.name);return}e.session.apply(`Rename ${i.name}`,e=>Xx(e,i.id,a))},a=()=>`#${(e.node?.color??8421504).toString(16).padStart(6,`0`)}`;return(()=>{var o=OC(),s=o.firstChild,c=s.nextSibling;return s.$$keydown=t=>{t.key===`Enter`?(t.preventDefault(),i(),r=!0):t.key===`Escape`&&(n(e.node?.name??``),t.currentTarget.blur())},s.addEventListener(`blur`,i),s.$$input=e=>n(e.currentTarget.value),s.addEventListener(`focus`,()=>{r=!0}),c.addEventListener(`change`,t=>{let n=e.node,r=Number.parseInt(t.currentTarget.value.slice(1),16);n&&Number.isInteger(r)&&e.session.apply(`Change ${n.name} Color`,e=>Zx(e,n.id,r))}),E(t=>{var n=!e.node,r=e.node?void 0:`Named when created`,i=!e.node;return n!==t.e&&(s.disabled=t.e=n),r!==t.t&&Qe(s,`placeholder`,t.t=r),i!==t.a&&(c.disabled=t.a=i),t},{e:void 0,t:void 0,a:void 0}),E(()=>s.value=t()),E(()=>c.value=a()),o})()}Ze([`input`,`keydown`]);var jC=Math.PI/180,MC=new Jp,NC=new hp,PC=new Z,FC=new Z;function IC(e,t=new hp){return t.setFromEuler(MC.set(e[0]*jC,e[1]*jC,e[2]*jC,`ZYX`))}function LC(e){return MC.setFromQuaternion(e,`ZYX`),[sx(MC.x/jC),sx(MC.y/jC),sx(MC.z/jC)]}function RC(e,t=new Rp){return t.compose(PC.set(...e.position),IC(e.rotation,NC),FC.set(...e.scale))}function zC(e,t,n,r,i){if(r===0)return e;let a=new hp().setFromAxisAngle(new Z(...n),r*jC);return $x(e,t,e=>{let{transform:t}=e,n=LC(a.clone().multiply(IC(t.rotation))),r=i?VC(t.position,i,e=>e.applyQuaternion(a)):t.position;return{...e,transform:{...t,rotation:n,position:r}}})}function BC(e,t,n,r){return n===1||!(n>0)?e:$x(e,t,e=>{let{transform:t}=e,[i,a,o]=t.scale,s=[sx(lx(i*n)),sx(lx(a*n)),sx(lx(o*n))],c=r?VC(t.position,r,e=>e.multiplyScalar(n)):t.position;return{...e,transform:{...t,scale:s,position:c}}})}function VC(e,t,n){let r=n(new Z(...e).sub(new Z(...t))).add(new Z(...t));return[cx(r.x),cx(r.y),cx(r.z)]}var HC={top:`Top`,bottom:`Bottom`,front:`Front`,back:`Back`,left:`Left`,right:`Right`,perspective:`Perspective`},UC={top:{right:[1,0,0],up:[0,1,0]},bottom:{right:[1,0,0],up:[0,-1,0]},front:{right:[1,0,0],up:[0,0,1]},back:{right:[-1,0,0],up:[0,0,1]},left:{right:[0,-1,0],up:[0,0,1]},right:{right:[0,1,0],up:[0,0,1]}},WC=[`smooth`,`facets`,`wireframe`],GC={smooth:`Smooth + Highlights`,facets:`Facets + Highlights`,wireframe:`Wireframe`},KC=e=>e.wireframe?`wireframe`:e.shaded;function qC(e,t){return t===`wireframe`?{...e,wireframe:!0}:{...e,wireframe:!1,shaded:t}}var JC=[`top`,`front`,`left`,`perspective`],YC=89*Math.PI/180,XC=45;function ZC(e){return{wireframe:e!==`perspective`,shaded:`smooth`,edgedFaces:!1}}function QC(e,t){let n=t.spacing*10;return e===`perspective`?{kind:`perspective`,target:[0,0,0],distance:n*3,yaw:-Math.PI/4,pitch:Math.PI/6,fov:XC}:{kind:`ortho`,type:e,target:[0,0,0],halfHeight:n}}function $C(e,t){let n=e.kind===`ortho`?e.halfHeight:e.distance*Math.tan(e.fov/2*Math.PI/180);if(t===`perspective`){if(e.kind===`perspective`)return e;let t=XC;return{kind:`perspective`,target:e.target,distance:n/Math.tan(t/2*Math.PI/180),yaw:-Math.PI/4,pitch:Math.PI/6,fov:t}}return{kind:`ortho`,type:t,target:e.target,halfHeight:n}}function ew(e){return e.kind===`ortho`?e.type:`perspective`}function tw(e,t){return[e[1]*t[2]-e[2]*t[1],e[2]*t[0]-e[0]*t[2],e[0]*t[1]-e[1]*t[0]]}function nw(e,t=0){if(e.kind===`ortho`){let{right:n,up:r}=UC[e.type],i=tw(n,r),a=Math.max(1e4,e.halfHeight*100,2*(t+Math.hypot(...e.target)));return{position:[e.target[0]+i[0]*a,e.target[1]+i[1]*a,e.target[2]+i[2]*a],right:n,up:r,forward:[-i[0],-i[1],-i[2]]}}let n=Math.cos(e.pitch),r=[n*Math.cos(e.yaw),n*Math.sin(e.yaw),Math.sin(e.pitch)],i=[e.target[0]+r[0]*e.distance,e.target[1]+r[1]*e.distance,e.target[2]+r[2]*e.distance],a=[-r[0],-r[1],-r[2]],o=iw(tw(a,[0,0,1]));return{position:i,right:o,up:tw(o,a),forward:a}}function rw(e,t){return t/(2*(e.kind===`ortho`?e.halfHeight:e.distance*Math.tan(e.fov/2*Math.PI/180)))}function iw(e){let t=Math.hypot(e[0],e[1],e[2])||1;return[e[0]/t,e[1]/t,e[2]/t]}var aw=1.15;function ow(e,t){let n=new Im,r=new Rp,i=new Z;for(let a of e.nodes){if(a.type!==`primitive`||a.hidden||t&&!t.has(a.id))continue;let{min:e,max:o}=Ou(zS(a));RC(a.transform,r);for(let t=0;t<8;t+=1)n.expandByPoint(i.set(t&1?o[0]:e[0],t&2?o[1]:e[1],t&4?o[2]:e[2]).applyMatrix4(r))}return n.isEmpty()?void 0:{min:[n.min.x,n.min.y,n.min.z],max:[n.max.x,n.max.y,n.max.z]}}function sw(e,t,n){let{min:r,max:i}=t,a=[(r[0]+i[0])/2,(r[1]+i[1])/2,(r[2]+i[2])/2],o=Number.isFinite(n)&&n>0?n:1;if(e.kind===`ortho`){let{right:t,up:n}=nw(e),s=0,c=0;for(let e=0;e<8;e+=1){let o=[e&1?i[0]-a[0]:r[0]-a[0],e&2?i[1]-a[1]:r[1]-a[1],e&4?i[2]-a[2]:r[2]-a[2]];s=Math.max(s,Math.abs(o[0]*t[0]+o[1]*t[1]+o[2]*t[2])),c=Math.max(c,Math.abs(o[0]*n[0]+o[1]*n[1]+o[2]*n[2]))}let l=Math.max(c,s/o)*aw;return{...e,target:a,halfHeight:l>0?l:e.halfHeight}}let s=Math.hypot(i[0]-r[0],i[1]-r[1],i[2]-r[2])/2,c=e.fov/2*Math.PI/180,l=Math.min(c,Math.atan(Math.tan(c)*o)),u=s*aw/Math.sin(l);return{...e,target:a,distance:u>0?u:e.distance}}function cw(e,t,n=0,r){let i=nw(e,n),a;if(e.kind===`ortho`){let n=r instanceof r_?r:new r_;n.left=-e.halfHeight*t,n.right=e.halfHeight*t,n.top=e.halfHeight,n.bottom=-e.halfHeight,n.near=1,n.far=dw(i.position,e.target)*2,a=n}else{let n=r instanceof n_?r:new n_;n.fov=e.fov,n.aspect=t,n.near=Math.max(1e-4,e.distance*.001),n.far=e.distance*1e3,a=n}return a.position.set(...i.position),a.up.set(...i.up),a.lookAt(...e.target),a.updateProjectionMatrix(),a.updateMatrixWorld(),{camera:a,frame:i}}function lw(e,t){let n=new Th,r=new Z(t.x,t.y,-1).unproject(e);return e instanceof r_?(n.origin.copy(r),n.direction.set(0,0,-1).transformDirection(e.matrixWorld)):(n.origin.setFromMatrixPosition(e.matrixWorld),n.direction.copy(r).sub(n.origin).normalize()),n}function uw(e,t,n){let r=t.clone().project(e);if(!(!Number.isFinite(r.z)||r.z<-1||r.z>1))return new mp((r.x+1)/2*n.x,(1-r.y)/2*n.y)}function dw(e,t){return Math.hypot(e[0]-t[0],e[1]-t[1],e[2]-t[2])}function fw(e,t,n,r=2){let i=Math.max(0,Math.floor(e)),a=Math.max(0,Math.floor(t));if(n!==void 0)return[{slot:n,x:0,y:0,width:i,height:a}];let o=Math.max(0,Math.floor((i-r)/2)),s=Math.max(0,Math.floor((a-r)/2)),c=Math.max(0,i-o-r),l=Math.max(0,a-s-r);return[{slot:0,x:0,y:0,width:o,height:s},{slot:1,x:o+r,y:0,width:c,height:s},{slot:2,x:0,y:s+r,width:o,height:l},{slot:3,x:o+r,y:s+r,width:c,height:l}]}function pw(e,t,n){return{x:e.width>0?(t-e.x)/e.width*2-1:0,y:e.height>0?1-(n-e.y)/e.height*2:0}}var mw={min:1e-4,max:1e8},hw={min:.001,max:1e9},gw=.008,_w=(e,t,n)=>Math.min(n,Math.max(t,e)),vw=(e,t,n)=>[e[0]+t[0]*n,e[1]+t[1]*n,e[2]+t[2]*n];function yw(e,t){let n=t===1?e*16:t===2?e*400:e;return Math.exp(_w(n,-400,400)*.0015)}function bw(e,t,n,r){if(e.kind===`perspective`)return{...e,distance:_w(e.distance*t,hw.min,hw.max)};let i=_w(e.halfHeight*t,mw.min,mw.max),{right:a,up:o}=nw(e),s=n.x*r*(e.halfHeight-i),c=n.y*(e.halfHeight-i);return{...e,halfHeight:i,target:vw(vw(e.target,a,s),o,c)}}function xw(e,t,n,r){let i=1/rw(e,Math.max(1,r)),{right:a,up:o}=nw(e);return{...e,target:vw(vw(e.target,a,-t*i),o,n*i)}}function Sw(e,t,n){return e.kind===`perspective`?{...e,yaw:e.yaw-t*gw,pitch:_w(e.pitch+n*gw,-YC,YC)}:e}var Cw=[`xy`,`xz`,`yz`],ww=500;function Tw(e){return e===`front`||e===`back`?`xz`:e===`left`||e===`right`?`yz`:`xy`}function Ew(e,t){let n=Math.min(ww,Math.max(50,e.majorEvery*5)),r=n*e.spacing,i=[],a=[],o=[],s=(e,n)=>t===`xy`?[e,n,0]:t===`xz`?[e,0,n]:[0,e,n];for(let t=-n;t<=n;t+=1){let n=t*e.spacing,c=t===0?o:t%e.majorEvery===0?a:i;c.push(...s(n,-r),...s(n,r)),c.push(...s(-r,n),...s(r,n))}return{minor:new Float32Array(i),major:new Float32Array(a),axes:new Float32Array(o),extent:r}}var Dw={smooth:4,facets:5,wire:6,edges:7,brackets:8},Ow=16777215,kw=5789784,Aw=.45;function jw(e){if(e.wireframe)return[Dw.wire];let t=e.shaded===`smooth`?Dw.smooth:Dw.facets;return e.edgedFaces?[t,Dw.brackets,Dw.edges]:[t,Dw.brackets]}var Mw=new Z,Nw=class{root=new fm;#e=new Map;#t=new Xh({color:Ow});#n=0;get reach(){return this.#n}get size(){return this.#e.size}sync(e,t){let n=new Set(t),r=new Set,i=!1;for(let t of e.nodes){if(t.type!==`primitive`||t.hidden)continue;r.add(t.id);let e=n.has(t.id),a=this.#e.get(t.id);if(!a){this.#e.set(t.id,this.#r(t,e)),i=!0;continue}if(a.node===t&&a.selected===e)continue;let o=a.node;a.node=t,a.selected=e,(o.kind!==t.kind||o.params!==t.params||o.modifiers!==t.modifiers)&&this.#i(a),o.transform!==t.transform&&this.#a(a),this.#o(a),i=!0}for(let[e,t]of this.#e)r.has(e)||(this.#c(t),this.#e.delete(e),i=!0);if(i){this.#n=0;for(let e of this.#e.values())this.#n=Math.max(this.#n,e.reach)}return i}dispose(){for(let e of this.#e.values())this.#c(e);this.#e.clear(),this.#t.dispose()}#r(e,t){let n=e=>new Tg({side:2,flatShading:e,shininess:30,specular:2763306,polygonOffset:!0,polygonOffsetFactor:1,polygonOffsetUnits:1}),r=new hh,i=new hh,a=new fm;a.matrixAutoUpdate=!1;let o={node:e,selected:t,bounds:{min:[0,0,0],max:[0,0,0]},reach:0,group:a,smooth:new Rh(r,n(!1)),facets:new Rh(r,n(!0)),wire:new cg(i,new Xh),edges:new cg(i,new Xh),brackets:new cg(new hh,this.#t)};return o.smooth.layers.set(Dw.smooth),o.facets.layers.set(Dw.facets),o.wire.layers.set(Dw.wire),o.edges.layers.set(Dw.edges),o.brackets.layers.set(Dw.brackets),a.add(o.smooth,o.facets,o.wire,o.edges,o.brackets),this.#i(o),this.#a(o),this.#o(o),this.root.add(a),o}#i(e){let t=zS(e.node),n=Pw(t);e.smooth.geometry.dispose(),e.smooth.geometry=n,e.facets.geometry=n;let r=Fw(t);e.wire.geometry.dispose(),e.wire.geometry=r,e.edges.geometry=r,e.bounds=Ou(t),e.brackets.geometry.dispose(),e.brackets.geometry=Lw(e.bounds),this.#s(e)}#a(e){RC(e.node.transform,e.group.matrix),e.group.matrixWorldNeedsUpdate=!0,this.#s(e)}#o(e){let{node:t,selected:n}=e,r=t.frozen?kw:t.color;e.smooth.material.color.setHex(r),e.facets.material.color.setHex(r),e.wire.material.color.setHex(n?Ow:r),n?e.edges.material.color.setHex(Ow):e.edges.material.color.setHex(r).multiplyScalar(Aw),e.brackets.visible=n}#s(e){let{min:t,max:n}=e.bounds;Mw.set((t[0]+n[0])/2,(t[1]+n[1])/2,(t[2]+n[2])/2).applyMatrix4(e.group.matrix);let r=Math.hypot(n[0]-t[0],n[1]-t[1],n[2]-t[2])/2*e.group.matrix.getMaxScaleOnAxis();e.reach=Mw.length()+r}#c(e){this.root.remove(e.group),e.smooth.geometry.dispose(),e.wire.geometry.dispose(),e.brackets.geometry.dispose();for(let t of[e.smooth.material,e.facets.material,e.wire.material,e.edges.material])t.dispose()}};function Pw(e){let t=e.faceVertices.length,n=new Float32Array(t*3);for(let r=0;r<t;r+=1){let t=e.faceVertices[r]*3;n[r*3]=e.positions[t],n[r*3+1]=e.positions[t+1],n[r*3+2]=e.positions[t+2]}let r=new hh;return r.setAttribute(`position`,new eh(n,3)),r.setAttribute(`normal`,new eh(Du(e),3)),r.setIndex(new eh(Tu(e),1)),r.computeBoundingSphere(),r}function Fw(e){let t=new hh;return t.setAttribute(`position`,new eh(e.positions,3)),t.setIndex(new eh(Eu(e),1)),t.computeBoundingSphere(),t}function Iw(e){let t=[0,1,2].map(t=>e.max[t]-e.min[t]),n=Math.max(...t)*.02,r=e.min.map(e=>e-n),i=e.max.map(e=>e+n),a=[];for(let e=0;e<8;e+=1){let t=[0,1,2].map(t=>e>>t&1?i[t]:r[t]);for(let n=0;n<3;n+=1){let o=(i[n]-r[n])/4*(e>>n&1?-1:1);if(o===0)continue;let s=t.slice();s[n]+=o,a.push(...t,...s)}}return new Float32Array(a)}function Lw(e){let t=new hh;return t.setAttribute(`position`,new eh(Iw(e),3)),t.computeBoundingSphere(),t}var Rw={background:8224125,minor:7303023,major:6052956,axes:4013373},zw={xy:1,xz:2,yz:3},Bw={right:-.55,up:.75,back:1,intensity:2.4},Vw={right:.6,up:-.45,back:-.7,intensity:.8},Hw=.75,Uw=class{canvas;onContextChange;#e;#t=new xm;#n=new Map;#r=new r_;#i=new n_;#a=new Set;#o=new Nw;#s=new a_(16777215,Bw.intensity);#c=new a_(16777215,Vw.intensity);#l=[];#u=[];#d=[];#f=0;#p=0;#m=!0;#h=!1;#g=!0;#_=1;constructor(e,t){this.canvas=e,this.onContextChange=t,this.#e=new Vb({canvas:e,antialias:!0,alpha:!0,preserveDrawingBuffer:!0,powerPreference:`high-performance`}),this.#e.autoClear=!1,this.#t.add(this.#o.root,new o_(16777215,Hw),this.#s,this.#c),e.addEventListener(`webglcontextlost`,this.#S),e.addEventListener(`webglcontextrestored`,this.#C)}info(){let e=this.#e.getContext(),t=String(e.getParameter(e.RENDERER)),n=String(e.getParameter(e.VENDOR));if(/^webkit webgl$/i.test(t)){let r=e.getExtension(`WEBGL_debug_renderer_info`);r&&(t=String(e.getParameter(r.UNMASKED_RENDERER_WEBGL)),n=String(e.getParameter(r.UNMASKED_VENDOR_WEBGL)))}return{renderer:t,vendor:n,version:String(e.getParameter(e.VERSION)),maxTextureSize:Number(e.getParameter(e.MAX_TEXTURE_SIZE)),maxSamples:Number(e.getParameter(e.MAX_SAMPLES))}}resize(e,t,n){this.#f=t,this.#e.setPixelRatio(n),this.#e.setSize(e,t,!1),this.#m=!0,this.invalidate()}setLayout(e){this.#l=e,this.#m=!0,this.invalidate()}setStates(e){let t=this.#u;this.#u=e,e.forEach((e,n)=>{e!==t[n]&&this.invalidate(n)})}setDisplays(e){let t=this.#d;this.#d=e,e.forEach((e,n)=>{e!==t[n]&&this.invalidate(n)})}setObjects(e,t){this.#o.sync(e,t)&&this.invalidate()}get reach(){return this.#o.reach}setGrid(e,t){this.#g=t,this.#_=e.spacing,this.#v();for(let t of Cw){let n=Ew(e,t),r=(e,n)=>{let r=new hh;r.setAttribute(`position`,new rh(e,3));let i=new cg(r,new Xh({color:n,depthWrite:!1}));return i.layers.set(zw[t]),i.renderOrder=-1,i.frustumCulled=!1,this.#t.add(i),i};this.#n.set(t,{minor:r(n.minor,Rw.minor),major:r(n.major,Rw.major),axes:r(n.axes,Rw.axes)})}this.invalidate()}invalidate(e){if(e===void 0)for(let e of this.#l)this.#a.add(e.slot);else this.#a.add(e);this.#p===0&&!this.#h&&(this.#p=requestAnimationFrame(this.#y))}dispose(){cancelAnimationFrame(this.#p),this.canvas.removeEventListener(`webglcontextlost`,this.#S),this.canvas.removeEventListener(`webglcontextrestored`,this.#C),this.#v(),this.#o.dispose(),this.#e.dispose()}#v(){for(let e of this.#n.values())for(let t of Object.values(e))this.#t.remove(t),t.geometry.dispose(),t.material.dispose();this.#n.clear()}#y=()=>{if(this.#p=0,this.#h)return;let e=this.#e;this.#m&&=(e.setScissorTest(!1),e.setClearColor(0,0),e.clear(),!1),e.setScissorTest(!0),e.setClearColor(new ym(Rw.background),1);for(let t of this.#l){let n=this.#u[t.slot];if(!this.#a.has(t.slot)||!n||t.width<1||t.height<1)continue;let r=this.#f-t.y-t.height;e.setViewport(t.x,r,t.width,t.height),e.setScissor(t.x,r,t.width,t.height),e.clear();let{camera:i,frame:a}=this.#x(n,t),o=Tw(ew(n)),s=this.#n.get(o);s&&this.#g&&(s.minor.visible=rw(n,t.height)*this.#_>=6,i.layers.enable(zw[o]));for(let e of jw(this.#d[t.slot]??ZC(ew(n))))i.layers.enable(e);this.#b(a),e.render(this.#t,i)}this.#a.clear()};#b(e){let t=(t,n)=>{let r=t=>e.right[t]*n.right+e.up[t]*n.up-e.forward[t]*n.back;t.position.set(r(0),r(1),r(2))};t(this.#s,Bw),t(this.#c,Vw)}#x(e,t){let n=e.kind===`ortho`?this.#r:this.#i,r=cw(e,t.width/t.height,this.#o.reach,n);return r.camera.layers.set(0),r}#S=e=>{e.preventDefault(),this.#h=!0,cancelAnimationFrame(this.#p),this.#p=0,this.onContextChange?.(!0)};#C=()=>{this.#h=!1,this.#m=!0,this.onContextChange?.(!1),this.invalidate()}},Ww=U(`<p class=sb-viewport-problem role=alert>`),Gw=U(`<div class=sb-viewports><canvas class=sb-viewport-canvas aria-hidden=true>`),Kw=U(`<span class=sb-menu-check aria-hidden=true>`),qw=U(`<span class=sb-menu-label>Edged Faces`),Jw=U(`<span class=sb-menu-label>`),Yw=U(`<section class=sb-viewport>`),Xw=U(`<div class=sb-region aria-hidden=true>`),Zw=[`top`,`bottom`,`front`,`back`,`left`,`right`,`perspective`];function Qw(e){let t,n,r,i,a,[o,s]=w({width:0,height:0}),[c,l]=w(),u=O(()=>fw(o().width,o().height,e.maximized)),d=e=>{let n=t.getBoundingClientRect();return{x:e.clientX-n.left,y:e.clientY-n.top}},f=e=>u().find(t=>e.x>=t.x&&e.x<t.x+t.width&&e.y>=t.y&&e.y<t.y+t.height),p=(t,n)=>{let i=u().find(e=>e.slot===t),a=e.views[t];if(!i||!a||i.width<1||i.height<1)return;let o=d(n);return{slot:t,state:a,display:e.displays[t]??ZC(ew(a)),camera:cw(a,i.width/i.height,r?.reach??0).camera,size:new mp(i.width,i.height),point:new mp(o.x-i.x,o.y-i.y),add:n.ctrlKey||n.metaKey,subtract:n.altKey,clone:n.shiftKey}},m=e=>{try{t.setPointerCapture?.(e.pointerId)}catch{}},h=e=>{t.hasPointerCapture?.(e.pointerId)&&t.releasePointerCapture(e.pointerId)};D(M(()=>e.editTool,()=>{a=void 0},{defer:!0})),N(()=>{try{r=new Uw(n,t=>e.onStatus(t?`The graphics context was lost. The viewports return when the browser restores it.`:`Graphics restored.`)),e.onRenderer(r.info())}catch{l(`This browser could not create a WebGL2 context, so the viewports cannot be drawn.`),e.onRenderer(void 0)}let i=()=>{let e=t.getBoundingClientRect();s({width:e.width,height:e.height})};i();let a=typeof ResizeObserver==`function`?new ResizeObserver(i):void 0;a?.observe(t),a||window.addEventListener(`resize`,i),t.addEventListener(`wheel`,y,{passive:!1}),P(()=>{a?.disconnect(),window.removeEventListener(`resize`,i),t.removeEventListener(`wheel`,y),r?.dispose(),r=void 0})}),D(()=>{let{width:t,height:n}=o(),i=u();r?.resize(t,n,window.devicePixelRatio||1),r?.setLayout(i),e.onLayout?.(i)}),D(()=>r?.setStates(e.views)),D(()=>r?.setDisplays(e.displays)),D(()=>r?.setGrid(e.grid,e.gridVisible)),D(()=>r?.setObjects(e.scene,e.selection));let g=n=>{let r=n.target;if(!t.contains(r))return;let o=r.closest(`.sb-viewport-label`);if(o){let t=Number(o.closest(`.sb-viewport`)?.dataset.slot);Number.isInteger(t)&&e.onActivate(t);return}let s=e.editTool;if(a&&s?.engaged()){if(n.button===2)s.cancel();else if(n.button===0){let e=p(a.slot,n);e&&s.down(e)&&m(n)}s.engaged()||(a=void 0);return}let c=f(d(n));if(!c)return;e.onActivate(c.slot);let l=e.views[c.slot];if(!l)return;let u;if(n.button===1)n.preventDefault(),u=n.altKey?`orbit`:`pan`;else if(n.button===0&&e.tool!==`select`)u=e.tool;else if(n.button===2&&e.tool!==`select`){e.onTool(`select`);return}if(u===`orbit`&&l.kind!==`perspective`){e.onStatus(`Arc Rotate works in the Perspective viewport in this preview.`);return}if(!u){if(n.button===0&&e.tool===`select`&&s){let e=p(c.slot,n);e&&s.down(e)&&m(n),s.engaged()&&(a={slot:c.slot})}else n.button===2&&e.tool===`select`&&!s?.cancel()&&e.onEditIdleCancel?.();return}i={slot:c.slot,mode:u,pointerId:n.pointerId,x:n.clientX,y:n.clientY},m(n)},_=t=>{if(!i&&a&&e.editTool){let n=p(a.slot,t);n&&e.editTool.move(n);return}if(!i||t.pointerId!==i.pointerId)return;let n=t.clientX-i.x,r=t.clientY-i.y;i.x=t.clientX,i.y=t.clientY;let o=e.views[i.slot],s=u().find(e=>e.slot===i?.slot);!o||!s||n===0&&r===0||e.onView(i.slot,i.mode===`pan`?xw(o,n,r,s.height):Sw(o,n,r))},v=t=>{if(!i&&a&&e.editTool){let n=e.editTool,r=p(a.slot,t);t.type===`pointercancel`?n.cancel():r&&n.up(r),h(t),n.engaged()||(a=void 0);return}!i||t.pointerId!==i.pointerId||(h(t),i=void 0)};function y(t){let n=d(t),r=f(n),i=r?e.views[r.slot]:void 0;!r||!i||(t.preventDefault(),e.onActivate(r.slot),e.onView(r.slot,bw(i,yw(t.deltaY,t.deltaMode),pw(r,n.x,n.y),r.width/Math.max(1,r.height))))}return(()=>{var r=Gw(),i=r.firstChild;r.$$contextmenu=e=>e.preventDefault(),r.addEventListener(`auxclick`,e=>e.preventDefault()),r.$$mousedown=e=>{e.button===1&&e.preventDefault()},r.addEventListener(`pointercancel`,v),r.$$pointerup=v,r.$$pointermove=_,r.$$pointerdown=g;var a=t;typeof a==`function`?st(a,r):t=r;var o=n;return typeof o==`function`?st(o,i):n=i,W(r,B(Ie,{get when(){return c()},get children(){var e=Ww();return W(e,c),e}}),null),W(r,B(Fe,{get each(){return u()},children:t=>{let n=()=>e.views[t.slot],r=()=>{let e=n();return e?ew(e):`perspective`},i=()=>e.displays[t.slot]??ZC(r());return(()=>{var n=Yw();return W(n,B(Ie,{get when(){return qe(()=>e.region?.slot===t.slot)()?e.region.region:void 0},children:e=>(()=>{var t=Xw();return E(n=>{var r=`${Math.min(e().x0,e().x1)}px`,i=`${Math.min(e().y0,e().y1)}px`,a=`${Math.abs(e().x1-e().x0)}px`,o=`${Math.abs(e().y1-e().y0)}px`;return r!==n.e&&at(t,`left`,n.e=r),i!==n.t&&at(t,`top`,n.t=i),a!==n.a&&at(t,`width`,n.a=a),o!==n.o&&at(t,`height`,n.o=o),n},{e:void 0,t:void 0,a:void 0,o:void 0}),t})()}),null),W(n,B(dl,{placement:`bottom-start`,gutter:2,get children(){return[B(dl.Trigger,{as:Zn,variant:`quiet`,size:`small`,class:`sb-viewport-label`,get"aria-label"(){return`${HC[r()]} viewport options`},get children(){return HC[r()]}}),B(dl.Portal,{get children(){return B(dl.Content,{class:`br-popup br-menu sb-menu`,get"aria-label"(){return`${HC[r()]} viewport`},get children(){return[B(Fe,{each:WC,children:n=>B(dl.CheckboxItem,{class:`br-menu-item sb-menu-item`,get checked(){return KC(i())===n},get textValue(){return GC[n]},onChange:()=>e.onDisplay(t.slot,qC(i(),n)),get children(){return[(()=>{var e=Kw();return W(e,B(dl.ItemIndicator,{get children(){return B(tr,{name:`check`})}})),e})(),(()=>{var e=Jw();return W(e,()=>GC[n]),e})()]}})}),B(dl.CheckboxItem,{class:`br-menu-item sb-menu-item`,get checked(){return i().edgedFaces},textValue:`Edged Faces`,onChange:()=>e.onDisplay(t.slot,{...i(),edgedFaces:!i().edgedFaces}),get children(){return[(()=>{var e=Kw();return W(e,B(dl.ItemIndicator,{get children(){return B(tr,{name:`check`})}})),e})(),qw()]}}),B(dl.Separator,{class:`br-menu-separator`}),B(Fe,{each:Zw,children:n=>B(dl.CheckboxItem,{class:`br-menu-item sb-menu-item`,get checked(){return r()===n},get textValue(){return HC[n]},onChange:()=>e.onViewType(t.slot,n),get children(){return[(()=>{var e=Kw();return W(e,B(dl.ItemIndicator,{get children(){return B(tr,{name:`check`})}})),e})(),(()=>{var e=Jw();return W(e,()=>HC[n]),e})()]}})}),B(dl.Separator,{class:`br-menu-separator`}),B(dl.Item,{class:`br-menu-item sb-menu-item`,textValue:`Maximize Viewport Toggle`,onSelect:()=>{e.onActivate(t.slot),e.onToggleMaximize()},get children(){return[Kw(),(()=>{var t=Jw();return W(t,()=>e.maximized===void 0?`Maximize Viewport`:`Show All Viewports`),t})()]}})]}})}})]}}),null),E(i=>{var a=e.active===t.slot,o=`${t.x}px`,s=`${t.y}px`,c=`${t.width}px`,l=`${t.height}px`,u=t.slot,d=r(),f=`${HC[r()]} viewport`;return a!==i.e&&n.classList.toggle(`sb-viewport--active`,i.e=a),o!==i.t&&at(n,`left`,i.t=o),s!==i.a&&at(n,`top`,i.a=s),c!==i.o&&at(n,`width`,i.o=c),l!==i.i&&at(n,`height`,i.i=l),u!==i.n&&Qe(n,`data-slot`,i.n=u),d!==i.s&&Qe(n,`data-view`,i.s=d),f!==i.h&&Qe(n,`aria-label`,i.h=f),i},{e:void 0,t:void 0,a:void 0,o:void 0,i:void 0,n:void 0,s:void 0,h:void 0}),n})()}}),null),E(t=>{var n=e.tool,i=e.editMode;return n!==t.e&&Qe(r,`data-tool`,t.e=n),i!==t.t&&Qe(r,`data-edit`,t.t=i),t},{e:void 0,t:void 0}),r})()}Ze([`pointerdown`,`pointermove`,`pointerup`,`mousedown`,`contextmenu`]);var $w={box:[`base`,`height`],cone:[`radius`,`height`,`radius2`],sphere:[`radius`],geosphere:[`radius`],cylinder:[`radius`,`height`],tube:[`radius`,`radius2`,`height`],torus:[`radius`,`radius2`],pyramid:[`base`,`height`],teapot:[`radius`],plane:[`base`]},eT={base:`Drag to set the base; release to continue.`,radius:`Drag to set the radius; release to continue.`,height:`Move the pointer to set the height, then click.`,radius2:`Move the pointer to set the second radius, then click.`},tT={right:[1,0,0],up:[0,1,0],normal:[0,0,1]};function nT(e){if(e.kind===`perspective`)return tT;let{right:t,up:n}=UC[e.type];return{right:t,up:n,normal:tw(t,n)}}function rT(e,t,n){return{kind:e,plane:t,anchor:n,step:0,corner:n,radius:0,radius2:0,height:0}}var iT=e=>$w[e.kind][e.step];function aT(e,t){let{anchor:n}=e;switch(iT(e)){case`base`:{let r=t.point[0]-n[0],i=t.point[1]-n[1];if(t.square){let e=Math.max(Math.abs(r),Math.abs(i));r=(r<0?-1:1)*e,i=(i<0?-1:1)*e}return{...e,corner:[n[0]+r,n[1]+i]}}case`radius`:return{...e,radius:Math.hypot(t.point[0]-n[0],t.point[1]-n[1])};case`radius2`:{let r=Math.hypot(t.point[0]-n[0],t.point[1]-n[1]);return{...e,radius2:e.kind===`torus`?Math.abs(r-e.radius):r}}case`height`:return{...e,height:t.height}}}function oT(e){let t=e.step+1;return t<$w[e.kind].length?{...e,step:t}:void 0}function sT(e){return $w[e.kind][0]===`radius`?e.radius===0:e.corner[0]===e.anchor[0]||e.corner[1]===e.anchor[1]}function cT(e,t){let{kind:n,anchor:r,corner:i,plane:a}=e,o={},s=r;switch(n){case`box`:case`plane`:case`pyramid`:s=[(r[0]+i[0])/2,(r[1]+i[1])/2],o.width=Math.abs(i[0]-r[0]),o[n===`pyramid`?`depth`:`length`]=Math.abs(i[1]-r[1]),n!==`plane`&&(o.height=e.height);break;case`sphere`:case`geosphere`:case`teapot`:o.radius=e.radius;break;case`cylinder`:o.radius=e.radius,o.height=e.height;break;case`cone`:o.radius1=e.radius,o.height=e.height,o.radius2=e.radius2;break;case`tube`:o.radius1=e.radius,o.radius2=e.radius2,o.height=e.height;break;case`torus`:o.radius1=e.radius,o.radius2=e.radius2;break}let c={};for(let e of Kb[n].params)c[e.key]=gu(e,o[e.key]??t[e.key]);let l=e=>cx(a.right[e]*s[0]+a.up[e]*s[1]);return{params:c,transform:{position:[l(0),l(1),l(2)],rotation:lT(a),scale:[1,1,1]}}}function lT(e){let t=new Rp().makeBasis(new Z(...e.right),new Z(...e.up),new Z(...e.normal));return LC(new hp().setFromRotationMatrix(t))}function uT(e,t,n){let r=new Z(...t.normal),i=e.direction.dot(r);if(Math.abs(i)<1e-9)return;let a=-e.origin.dot(r)/i;if(!n&&a<0)return;let o=e.at(a,new Z);return[sx(o.dot(new Z(...t.right))),sx(o.dot(new Z(...t.up)))]}function dT(e,t,n){let r=new Z(...t.normal),i=new Z(...t.right).multiplyScalar(n[0]).addScaledVector(new Z(...t.up),n[1]),a=e.direction.dot(r);if(Math.abs(a)>.99)return;let o=e.origin.clone().sub(i);return(o.dot(r)-o.dot(e.direction)*a)/(1-a*a)}function fT(e,t){return sx(Math.round(e/t)*t)}var pT=new WeakMap,mT=new WeakMap,hT=new WeakMap,gT=(e,t,n)=>{let r=e.get(t);return r===void 0&&(r=n(t),e.set(t,r)),r};function _T(e){return e.nodes.flatMap(e=>e.type===`primitive`&&!e.hidden&&!e.frozen?[{id:e.id,mesh:zS(e),matrix:RC(e.transform)}]:[])}function vT(e,t,n){let r=1/0,i,a=new Rp,o=new Q,s=new Z,c=new Z;for(let l of e){a.copy(l.matrix).invert(),s.copy(t.origin).applyMatrix4(a),c.copy(t.direction).applyMatrix3(o.setFromMatrix4(a));let e=ST(l.mesh,s,c,n);e!==void 0&&e<r&&(r=e,i=l.id)}return i}function yT(e,t,n,r,i=4){let a;for(let o of e){let e=xT(o,t,n),s=gT(mT,o.mesh,Eu),c=1/0,l=1/0;for(let t=0;t<s.length;t+=2){let n=e[s[t]],i=e[s[t+1]];if(!n||!i)continue;let a=wT(r,n,i);a<c&&(c=a,l=Math.min(n.depth,i.depth))}c>i||(!a||c<a.distance-.5||Math.abs(c-a.distance)<=.5&&l<a.depth)&&(a={id:o.id,distance:c,depth:l})}return a?.id}function bT(e,t,n,r){let i={x0:Math.min(r.x0,r.x1),y0:Math.min(r.y0,r.y1),x1:Math.max(r.x0,r.x1),y1:Math.max(r.y0,r.y1)},a=e=>e.x>=i.x0&&e.x<=i.x1&&e.y>=i.y0&&e.y<=i.y1;return e.filter(e=>{let r=xT(e,t,n);if(r.some(e=>e!==void 0&&a(e)))return!0;let o=gT(mT,e.mesh,Eu);for(let e=0;e<o.length;e+=2){let t=r[o[e]],n=r[o[e+1]];if(t&&n&&TT(t,n,i))return!0}return!1}).map(e=>e.id)}function xT(e,t,n){let{positions:r}=e.mesh,i=new Z,a=[];for(let o=0;o<r.length;o+=3){i.set(r[o],r[o+1],r[o+2]).applyMatrix4(e.matrix);let s=uw(t,i,n);s&&(s.depth=i.distanceToSquared(t.position)),a.push(s)}return a}function ST(e,t,n,r){if(!CT(e,t,n,r))return;let i=gT(pT,e,Tu),{positions:a,faceVertices:o}=e,s;for(let e=0;e<i.length;e+=3){let c=o[i[e]]*3,l=o[i[e+1]]*3,u=o[i[e+2]]*3,d=a[l]-a[c],f=a[l+1]-a[c+1],p=a[l+2]-a[c+2],m=a[u]-a[c],h=a[u+1]-a[c+1],g=a[u+2]-a[c+2],_=n.y*g-n.z*h,v=n.z*m-n.x*g,y=n.x*h-n.y*m,b=d*_+f*v+p*y;if(Math.abs(b)<1e-12)continue;let x=1/b,S=t.x-a[c],C=t.y-a[c+1],w=t.z-a[c+2],T=(S*_+C*v+w*y)*x;if(T<0||T>1)continue;let E=C*p-w*f,D=w*d-S*p,O=S*f-C*d,k=(n.x*E+n.y*D+n.z*O)*x;if(k<0||T+k>1)continue;let A=(m*E+h*D+g*O)*x;(r||A>0)&&(s===void 0||A<s)&&(s=A)}return s}function CT(e,t,n,r){let{min:i,max:a}=gT(hT,e,Ou),o=r?-1/0:0,s=1/0,c=[t.x,t.y,t.z],l=[n.x,n.y,n.z];for(let e=0;e<3;e+=1){let t=(a[e]-i[e])*1e-6+1e-9;if(Math.abs(l[e])<1e-15){if(c[e]<i[e]-t||c[e]>a[e]+t)return!1;continue}let n=(i[e]-t-c[e])/l[e],r=(a[e]+t-c[e])/l[e];if(n>r&&([n,r]=[r,n]),o=Math.max(o,n),s=Math.min(s,r),o>s)return!1}return!0}function wT(e,t,n){let r=n.x-t.x,i=n.y-t.y,a=r*r+i*i,o=a===0?0:Math.max(0,Math.min(1,((e.x-t.x)*r+(e.y-t.y)*i)/a));return Math.hypot(e.x-(t.x+o*r),e.y-(t.y+o*i))}function TT(e,t,n){let r=0,i=1,a=t.x-e.x,o=t.y-e.y;for(let[t,s]of[[-a,e.x-n.x0],[a,n.x1-e.x],[-o,e.y-n.y0],[o,n.y1-e.y]]){if(t===0){if(s<0)return!1;continue}let e=s/t;if(t<0){if(e>i)return!1;r=Math.max(r,e)}else{if(e<r)return!1;i=Math.min(i,e)}}return r<=i}var ET=`Click or drag to select objects.`,DT={move:`Drag an object to move the selection; Shift-drag moves a copy.`,rotate:`Drag an object up or down to rotate the selection; Shift-drag rotates a copy.`,scale:`Drag an object up or down to scale the selection; Shift-drag scales a copy.`},OT=.5,kT=.01,AT={move:`Move`,rotate:`Rotate`,scale:`Scale`},jT=e=>({x:e.point.x/e.size.x*2-1,y:1-e.point.y/e.size.y*2}),MT=e=>e.state.kind===`ortho`;function NT(e,t){let n=_T(e.scene());return t.display.wireframe?yT(n,t.camera,t.size,t.point):vT(n,lw(t.camera,jT(t)),MT(t))}function PT(e,t,n,r){return n.subtract?e.filter(e=>!t.includes(e)):n.add?r?t.reduce((e,t)=>e.includes(t)?e.filter(e=>e!==t):[...e,t],[...e]):[...e,...t.filter(t=>!e.includes(t))]:[...t]}function FT(e){let t,n=(e,t)=>({x0:e.x,y0:e.y,x1:t.x,y1:t.y});return{down(e){return t={pointer:e,dragging:!1},!0},move(r){t&&(!t.dragging&&t.pointer.point.distanceTo(r.point)<3||(t.dragging=!0,e.region({slot:t.pointer.slot,region:n(t.pointer.point,r.point)})))},up(r){let i=t;if(t=void 0,!i)return;e.region(void 0);let{session:a}=e;if(i.dragging){let e=bT(_T(a.scene()),r.camera,r.size,n(i.pointer.point,r.point));a.select(PT(a.selection(),e,i.pointer,!1))}else{let e=NT(a,i.pointer);a.select(PT(a.selection(),e?[e]:[],i.pointer,!0))}},cancel(){return t?(t=void 0,e.region(void 0),!0):!1},engaged:()=>t!==void 0}}function IT(e,t){let n=FT(e),r=!1,i,a=(t,n)=>{let r=uT(lw(t.camera,jT(t)),n,MT(t));if(!r||!e.snapping())return r;let i=e.grid().spacing;return[fT(r[0],i),fT(r[1],i)]},o=(e,t,n,r)=>dT(lw(e.camera,jT(e)),t,n)??(r.point.y-e.point.y)/rw(e.state,e.size.y),s=t=>{let{plane:n,from:r,start:s,fromHeight:c}=i;if(!r)return;let l=e.constraint();if(l===`z`){let i=o(t,n,r,s)-c;return e.snapping()&&(i=fT(i,e.grid().spacing)),[n.normal[0]*i,n.normal[1]*i,n.normal[2]*i]}let u=a(t,n);if(!u)return;let d=l===`y`?0:u[0]-r[0],f=l===`x`?0:u[1]-r[1];return[n.right[0]*d+n.up[0]*f,n.right[1]*d+n.up[1]*f,n.right[2]*d+n.up[2]*f]};return{down(s){let{session:c}=e,l=NT(c,s);if(!l)return r=!0,n.down(s);if(c.selection().includes(l)){if(s.add)return c.select(c.selection().filter(e=>e!==l)),!1}else c.select(s.add?[...c.selection(),l]:[l]);let u=nT(s.state),d=a(s,u);if(t===`move`&&!d)return!1;let f=c.scene(),p=c.selection(),m=s.clone?nS(f,p).ids:p,h=p.length>1?ow(f,new Set(p)):void 0,g=h&&[(h.min[0]+h.max[0])/2,(h.min[1]+h.max[1])/2,(h.min[2]+h.max[2])/2],_=p.length===1?zT(c,p[0]):`${p.length} Objects`;return i={start:s,plane:u,from:d,fromHeight:d?o(s,u,d,s):0,sources:p,ids:m,clone:s.clone,center:g,gesture:c.gesture(`${s.clone?`Clone`:AT[t]} ${_}`,s.clone?m:void 0),moving:!1},!0},move(a){if(r)return n.move(a);if(!i||!i.moving&&i.start.point.distanceTo(a.point)<3)return;i.moving=!0;let{plane:o,sources:c,ids:l,clone:u,center:d,start:f,gesture:p}=i,m=e=>u?nS(e,c).scene:e;if(t===`move`){let t=s(a);if(!t)return;p.update(e=>eS(m(e),l,t)),e.prompt(`Move X ${LT(t[0])}  Y ${LT(t[1])}  Z ${LT(t[2])}`)}else if(t===`rotate`){let t=(f.point.y-a.point.y)*OT;e.angleSnapping()&&(t=Math.round(t/5)*5);let n=e.constraint(),r=n===`x`?o.right:n===`y`?o.up:o.normal;p.update(e=>zC(m(e),l,r,t,d)),e.prompt(`Rotate ${LT(t)}° about ${n===`x`?`X`:n===`y`?`Y`:`Z`}`)}else{let t=Math.exp((f.point.y-a.point.y)*kT);p.update(e=>BC(m(e),l,t,d)),e.prompt(`Scale ${LT(t*100)}%`)}},up(a){if(r)return r=!1,n.up(a);i&&(i.gesture.commit(),i=void 0,e.prompt(DT[t]))},cancel(){return r?(r=!1,n.cancel()):i?(i.gesture.cancel(),i=void 0,e.prompt(DT[t]),!0):!1},engaged:()=>r||i!==void 0}}var LT=e=>String(Number(sx(e).toPrecision(6)));function RT(e,t){let n,r=t=>{let r=n,{plane:i}=r.creation,a=lw(t.camera,jT(t)),o=uT(a,i,MT(t))??r.last,s=dT(a,i,r.from)??(r.fromY-t.point.y)/rw(t.state,t.size.y);if(e.snapping()){let t=e.grid().spacing;o=[fT(o[0],t),fT(o[1],t)],s=fT(s,t)}return r.last=o,{point:o,height:s,square:t.add}},i=()=>{let r=n,{params:i,transform:a}=cT(r.creation,e.creationParams(t)),o={...r.node,params:i,transform:a};r.gesture.update(e=>Kx(e,o))},a=r=>{let i=n,a=oT(i.creation);if(!a){i.gesture.commit(),n=void 0,e.created?.(i.node.id),e.prompt(`Created ${i.node.name}. Drag to create another ${Kb[t].label}.`);return}i.creation=a,i.from=i.last,i.fromY=r.point.y,e.prompt(eT[iT(a)])};return{down(o){if(n)return n.creation=aT(n.creation,r(o)),i(),a(o),!1;let s=nT(o.state),c=uT(lw(o.camera,jT(o)),s,MT(o));if(!c)return!1;let l=e.grid().spacing,u=e.snapping()?[fT(c[0],l),fT(c[1],l)]:c,d=e.session.scene(),f=yx(d.nodes),p=bx(d.nodes,Kb[t].prefix),m=ux[Number(f.slice(1))%ux.length];return n={creation:rT(t,s,u),gesture:e.session.gesture(`Create ${p}`,[f]),node:{type:`primitive`,id:f,name:p,kind:t,color:m,hidden:!1,frozen:!1,modifiers:[],extraParams:{},extra:{}},from:u,fromY:o.point.y,last:u},e.prompt(eT[iT(n.creation)]),!0},move(e){n&&(n.creation=aT(n.creation,r(e)),i())},up(o){if(!(!n||n.creation.step!==0)){if(n.creation=aT(n.creation,r(o)),sT(n.creation)){n.gesture.cancel(),n=void 0,e.prompt(`Drag to create a ${Kb[t].label}.`);return}i(),a(o)}},cancel(){return n?(n.gesture.cancel(),n=void 0,e.prompt(`Drag to create a ${Kb[t].label}.`),!0):!1},engaged:()=>n!==void 0}}function zT(e,t){return e.scene().nodes.find(e=>e.id===t)?.name??`Object`}function BT(e){return e.kind===`create`?`Drag in a viewport to create a ${Kb[e.primitive].label}.`:e.kind===`select`?ET:DT[e.kind]}var VT={x:`X`,y:`Y`,z:`Z`,xy:`XY`};function HT(e,t){let[n,r]=w({kind:`select`}),[i,a]=w(!1),[o,s]=w(!1),[c,l]=w(`xy`),[u,d]=w(),[f,p]=w({}),[m,h]=w(),g=e=>f()[e]??vu(Kb[e].params),_={session:e,snapping:i,angleSnapping:o,constraint:c,grid:()=>e.scene().grid,creationParams:g,prompt:t,region:d,created:h},[v,y]=w(FT(_)),b=()=>v().cancel(),x=e=>{b(),r(e),y(e.kind===`create`?RT(_,e.primitive):e.kind===`select`?FT(_):IT(_,e.kind)),t(BT(e))},S=()=>{let e=n();return e.kind===`create`?e.primitive:void 0},C=t=>t.length===1?e.scene().nodes.find(e=>e.id===t[0])?.name??`Object`:`${t.length} Objects`,T=t=>()=>{if(b())return;let n=e.selection();n.length>0&&t(n)},E=t=>e.scene().nodes.filter(e=>e.type===`primitive`&&e[t]).map(e=>e.id);return{mainTool:n,choose:x,creating:S,pointerTool:v,interrupt:b,region:u,lastCreated:m,paramsFor:g,snapping:i,angleSnapping:o,constraint:c,toggleSnap:()=>{a(!i()),t(i()?`Snap to grid points is on.`:`Snap to grid points is off.`)},toggleAngleSnap:()=>{s(!o()),t(o()?`Angle snap is on: rotations go in 5° steps.`:`Angle snap is off.`)},constrain:e=>{l(e),t(e===`xy`?`Moves follow the view's plane; rotations turn about its Z axis.`:`Moves and rotations follow the ${VT[e]} axis.`)},setParams:(e,t)=>p({...f(),[e]:t}),deleteSelection:T(t=>{e.apply(`Delete ${C(t)}`,e=>qx(e,new Set(t)),[])}),cloneSelection:T(t=>{let n=nS(e.scene(),t).ids;e.apply(`Clone ${C(t)}`,e=>nS(e,t).scene,n)}),hideSelection:T(t=>{e.apply(`Hide ${C(t)}`,e=>tS(e,t,`hidden`,!0))}),hideUnselected:()=>{b();let t=new Set(e.selection()),n=e.scene().nodes.filter(e=>e.type===`primitive`&&!e.hidden&&!t.has(e.id)).map(e=>e.id);n.length>0&&e.apply(`Hide Unselected`,e=>tS(e,n,`hidden`,!0))},unhideAll:()=>{b();let t=E(`hidden`);t.length>0&&e.apply(`Unhide All`,e=>tS(e,t,`hidden`,!1))},freezeSelection:T(t=>{e.apply(`Freeze ${C(t)}`,e=>tS(e,t,`frozen`,!0))}),unfreezeAll:()=>{b();let t=E(`frozen`);t.length>0&&e.apply(`Unfreeze All`,e=>tS(e,t,`frozen`,!1))},selectAll:()=>{b(),e.select(e.scene().nodes.map(e=>e.id))},selectNone:()=>{b(),e.select([])},selectInvert:()=>{b();let t=new Set(e.selection());e.select(e.scene().nodes.filter(e=>!t.has(e.id)).map(e=>e.id))}}}var UT={KeyT:`top`,KeyF:`front`,KeyL:`left`,KeyP:`perspective`,KeyB:`bottom`},WT={F5:`x`,F6:`y`,F7:`z`,F8:`xy`};function GT(e){return/Mac|iPhone|iPad/i.test(e)}function KT(e){return e.code?e.code:/^[a-z]$/i.test(e.key)?`Key${e.key.toUpperCase()}`:e.key}function qT(e,t){let n=KT(e);if((t?e.metaKey&&!e.ctrlKey:e.ctrlKey&&!e.metaKey)&&!e.altKey)return n===`KeyO`&&!e.shiftKey?`open`:n===`KeyS`?e.shiftKey?`save_as`:`save`:n===`KeyZ`?e.shiftKey?`redo`:`undo`:n===`KeyY`&&!e.shiftKey&&!t?`redo`:e.shiftKey?void 0:n===`KeyA`?`select_all`:n===`KeyD`?`select_none`:n===`KeyI`?`select_invert`:n===`KeyV`?`clone`:void 0;if(e.ctrlKey||e.metaKey)return;if(e.altKey)return n===`KeyW`&&!e.shiftKey?`toggle_maximize`:void 0;if(e.shiftKey)return;if(n===`Escape`)return`cancel_tool`;if(n===`F3`)return`toggle_wireframe`;if(n===`F4`)return`toggle_edged_faces`;if(n===`Delete`||n===`Backspace`)return`delete`;if(n===`KeyQ`)return`tool_select`;if(n===`KeyW`)return`tool_move`;if(n===`KeyE`)return`tool_rotate`;if(n===`KeyR`)return`tool_scale`;if(n===`KeyS`)return`toggle_snap`;if(n===`KeyA`)return`toggle_angle_snap`;let r=WT[n];if(r)return`constrain_${r}`;if(n===`KeyH`)return`select_by_name`;if(n===`KeyG`)return`toggle_grid`;if(n===`KeyZ`)return`zoom_extents_all`;let i=UT[n];return i?`view_${i}`:void 0}function JT(e,t){let n=t?`⌘`:`Ctrl+`;switch(e){case`open`:return`${n}O`;case`save`:return`${n}S`;case`save_as`:return t?`⇧⌘S`:`Ctrl+Shift+S`;case`undo`:return`${n}Z`;case`redo`:return t?`⇧⌘Z`:`Ctrl+Y`;case`toggle_wireframe`:return`F3`;case`toggle_edged_faces`:return`F4`;case`tool_select`:return`Q`;case`tool_move`:return`W`;case`tool_rotate`:return`E`;case`tool_scale`:return`R`;case`toggle_snap`:return`S`;case`toggle_angle_snap`:return`A`;case`constrain_x`:return`F5`;case`constrain_y`:return`F6`;case`constrain_z`:return`F7`;case`constrain_xy`:return`F8`;case`clone`:return`${n}V`;case`delete`:return`Delete`;case`select_all`:return`${n}A`;case`select_none`:return`${n}D`;case`select_invert`:return`${n}I`;case`select_by_name`:return`H`;case`toggle_maximize`:return t?`⌥W`:`Alt+W`;case`toggle_grid`:return`G`;case`zoom_extents_all`:return`Z`;case`cancel_tool`:return`Esc`;case`view_top`:return`T`;case`view_front`:return`F`;case`view_left`:return`L`;case`view_perspective`:return`P`;case`view_bottom`:return`B`;default:return}}var YT=U(`<nav class=sb-menubar aria-label="Main menu">`),XT=U(`<span class=sb-menu-check aria-hidden=true>`),ZT=U(`<span class=sb-menu-label>`),QT=U(`<span class=sb-menu-shortcut>`);function $T(e){return(()=>{var t=YT();return W(t,B(Fe,{get each(){return e.menus},children:e=>B(dl,{placement:`bottom-start`,gutter:2,get children(){return[B(dl.Trigger,{as:Zn,variant:`quiet`,size:`small`,class:`sb-menubar-trigger`,get"data-menu"(){return e.id},get children(){return e.label}}),B(dl.Portal,{get children(){return B(dl.Content,{class:`br-popup br-menu sb-menu`,get"aria-label"(){return e.label},get children(){return B(Fe,{get each(){return e.entries},children:e=>e.kind===`separator`?B(dl.Separator,{class:`br-menu-separator`}):B(eE,{item:e})})}})}})]}})}),null),W(t,()=>e.tools,null),t})()}function eE(e){let t=()=>[(()=>{var t=XT();return W(t,B(Ie,{get when(){return e.item.checked!==void 0},get children(){return B(dl.ItemIndicator,{get children(){return B(tr,{name:`check`})}})}})),t})(),(()=>{var t=ZT();return W(t,()=>e.item.label),t})(),B(Ie,{get when(){return e.item.shortcut},get children(){var t=QT();return W(t,()=>e.item.shortcut),t}})];return B(Ie,{get when(){return e.item.checked!==void 0},get fallback(){return B(dl.Item,{class:`br-menu-item sb-menu-item`,get"data-item"(){return e.item.id},get disabled(){return!e.item.enabled},get textValue(){return e.item.label},onSelect:()=>e.item.run?.(),get children(){return t()}})},get children(){return B(dl.CheckboxItem,{class:`br-menu-item sb-menu-item`,get"data-item"(){return e.item.id},get disabled(){return!e.item.enabled},get textValue(){return e.item.label},get checked(){return e.item.checked},onChange:()=>e.item.run?.(),get children(){return t()}})}})}var tE={kind:`separator`},nE=e=>({kind:`item`,id:e,label:`Not available in this preview`,enabled:!1});function rE(e,t){let n=t=>JT(t,e.mac),r=!e.busy,i=(e,t,n,r,i,a)=>({kind:`item`,id:e,label:t,enabled:n,run:r,...i?{shortcut:i}:{},...a===void 0?{}:{checked:a}});return[{id:`file`,label:`File`,entries:[i(`file.new`,`New`,r,t.newScene),i(`file.open`,`Open…`,r&&e.canOpen,t.open,n(`open`)),tE,i(`file.save`,`Save`,r&&e.canSave,t.save,n(`save`)),i(`file.save_as`,`Save As…`,r&&e.canSave,t.saveAs,n(`save_as`)),i(`file.export`,`Export Scene Description (JSON)…`,r&&e.canExport,t.exportDescription),tE,i(`file.scene`,`Scene Settings…`,!0,t.sceneSettings)]},{id:`edit`,label:`Edit`,entries:[i(`edit.undo`,e.undoLabel?`Undo ${e.undoLabel}`:`Undo`,e.undoLabel!==void 0,t.undo,n(`undo`)),i(`edit.redo`,e.redoLabel?`Redo ${e.redoLabel}`:`Redo`,e.redoLabel!==void 0,t.redo,n(`redo`)),tE,i(`edit.hold`,`Hold`,!0,t.hold),i(`edit.fetch`,`Fetch`,e.canFetch,t.fetchHeld),tE,i(`edit.delete`,`Delete`,e.hasSelection,t.deleteSelection,n(`delete`)),i(`edit.clone`,`Clone`,e.hasSelection,t.cloneSelection,n(`clone`)),tE,i(`edit.select_all`,`Select All`,e.hasObjects,t.selectAll,n(`select_all`)),i(`edit.select_none`,`Select None`,e.hasSelection,t.selectNone,n(`select_none`)),i(`edit.select_invert`,`Select Invert`,e.hasObjects,t.selectInvert,n(`select_invert`)),i(`edit.select_by_name`,`Select by Name…`,e.hasObjects,t.selectByName,n(`select_by_name`))]},{id:`view`,label:`View`,entries:[...[`top`,`bottom`,`front`,`back`,`left`,`right`,`perspective`].map(r=>i(`view.${r}`,HC[r],!0,()=>t.setActiveView(r),n(`view_${r}`),e.activeView===r)),tE,i(`view.wireframe`,`Wireframe`,!0,t.toggleWireframe,n(`toggle_wireframe`),e.activeDisplay.wireframe),i(`view.edged`,`Edged Faces`,!0,t.toggleEdgedFaces,n(`toggle_edged_faces`),e.activeDisplay.edgedFaces),tE,i(`view.maximize`,`Maximize Active Viewport`,!0,t.toggleMaximize,n(`toggle_maximize`),e.maximized),i(`view.grid`,`Show Home Grid`,!0,t.toggleGrid,n(`toggle_grid`),e.gridVisible),i(`view.extents`,`Zoom Extents All`,!0,t.zoomExtentsAll,n(`zoom_extents_all`)),tE,i(`view.hide`,`Hide Selection`,e.hasSelection,t.hideSelection),i(`view.hide_unselected`,`Hide Unselected`,e.hasObjects,t.hideUnselected),i(`view.unhide`,`Unhide All`,e.hasHidden,t.unhideAll),i(`view.freeze`,`Freeze Selection`,e.hasSelection,t.freezeSelection),i(`view.unfreeze`,`Unfreeze All`,e.hasFrozen,t.unfreezeAll)]},{id:`model`,label:`Model`,entries:Wb.map(n=>i(`model.${n}`,Kb[n].label,!0,()=>t.create(n),void 0,e.creating===n))},{id:`animation`,label:`Animation`,entries:[nE(`animation.none`)]},{id:`materials`,label:`Materials`,entries:[nE(`materials.none`)]},{id:`rendering`,label:`Rendering`,entries:[nE(`rendering.none`)]},{id:`help`,label:`Help`,entries:[i(`help.shortcuts`,`Keyboard Shortcuts`,!0,t.shortcuts),i(`help.system`,`System Check`,!0,t.systemCheck),tE,i(`help.about`,`About Shumbark Studio 3D`,!0,t.about)]}]}var iE=U(`<svg class=br-icon viewBox="0 0 24 24"fill=none stroke=currentColor stroke-width=1.5 stroke-linecap=round stroke-linejoin=round aria-hidden=true>`),aE=U(`<svg><path></svg>`,!1,!0,!1),oE=U(`<span class=sb-unsaved>Unsaved changes`),sE=U(`<footer class=sb-statusbar><p class=sb-selection></p><p class=sb-prompt role=status aria-live=polite></p><p class=sb-document><span class=sb-document-name></span></p><p class=sb-grid-label></p><div class=sb-navigation role=toolbar aria-label="Viewport navigation">`),cE={extents:[`M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5`,`M9 9h6v6H9z`],pan:[`M12 3v18M3 12h18`,`m9 6 3-3 3 3M9 18l3 3 3-3M6 9l-3 3 3 3M18 9l3 3-3 3`],maximize:[`M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z`]};function lE(e){return(()=>{var t=iE();return W(t,B(Fe,{get each(){return cE[e.name]},children:e=>(()=>{var t=aE();return Qe(t,`d`,e),t})()})),t})()}function uE(e){let t=t=>e.onTool(e.tool===t?`select`:t);return(()=>{var n=sE(),r=n.firstChild,i=r.nextSibling,a=i.nextSibling,o=a.firstChild,s=a.nextSibling,c=s.nextSibling;return W(r,()=>e.selectionLabel),W(i,()=>e.status),W(o,()=>e.documentLabel),W(a,B(Ie,{get when(){return e.dirty},get children(){return oE()}}),null),W(s,()=>e.gridLabel),W(c,B(Zn,{variant:`quiet`,size:`small`,class:`sb-nav-button`,"aria-label":`Zoom Extents All`,title:`Zoom Extents All (Z)`,onClick:()=>e.onZoomExtentsAll(),get children(){return B(lE,{name:`extents`})}}),null),W(c,B(Zn,{variant:`quiet`,size:`small`,class:`sb-nav-button`,"aria-label":`Pan View`,title:`Pan View: drag in a viewport (or drag with the middle button)`,get"aria-pressed"(){return e.tool===`pan`},get"data-active"(){return e.tool===`pan`?``:void 0},onClick:()=>t(`pan`),get children(){return B(lE,{name:`pan`})}}),null),W(c,B(Zn,{variant:`quiet`,size:`small`,class:`sb-nav-button`,"aria-label":`Arc Rotate`,title:`Arc Rotate: drag in the Perspective viewport (or Alt + middle button)`,get"aria-pressed"(){return e.tool===`orbit`},get"data-active"(){return e.tool===`orbit`?``:void 0},onClick:()=>t(`orbit`),get children(){return B(tr,{name:`orbit`})}}),null),W(c,B(Zn,{variant:`quiet`,size:`small`,class:`sb-nav-button`,"aria-label":`Maximize Viewport Toggle`,title:`Maximize Viewport Toggle (Alt+W)`,get"aria-pressed"(){return e.maximized},onClick:()=>e.onToggleMaximize(),get children(){return B(lE,{name:`maximize`})}}),null),E(()=>Qe(a,`title`,e.documentLabel)),n})()}var dE=1024*1024;async function fE(e){let{view:t,renderer:n}=e,r=[{label:`Branespace host`,value:t?`Workspace app (bridge v5), view ${t.viewTypeId}`:`Not connected`},{label:`File actions`,value:t&&t.fileAccess.length?t.fileAccess.join(`, `):`None`},{label:`Workers`,value:t?.workerAccess?`Allowed for this view`:`Not available`},{label:`Graphics`,value:n?`WebGL2, ${n.renderer}`:`WebGL2 is not available`}];return n&&(r.push({label:`Graphics vendor`,value:n.vendor}),r.push({label:`Largest texture`,value:`${n.maxTextureSize} px`}),r.push({label:`Multisampling`,value:`Up to ${n.maxSamples} samples`})),r.push({label:`Compression`,value:typeof CompressionStream==`function`?`Available (deflate)`:`Not available`}),r.push({label:`SHA-256`,value:globalThis.crypto?.subtle?`Available`:`Not available`}),r.push({label:`Compute round trip`,value:await mE(e.compute)}),r.push({label:`Compute context`,value:await pE(e.compute)}),r.push({label:`Viewport area`,value:`${Math.round(e.viewport.width)} × ${Math.round(e.viewport.height)} px at ${e.pixelRatio}× pixel ratio`}),r}async function pE(e){try{let t=await e.run(`probe.capabilities`,{}),n=e=>e?`yes`:`no`;return`${t.secureContext?`Secure context`:`Not a secure context`}: WebCrypto ${n(t.webCrypto)}, WebGPU ${n(t.webGpu)}, deflate ${n(t.compression)}, OffscreenCanvas ${n(t.offscreenCanvas)}`}catch(e){return`Failed: ${e instanceof Error?e.message:`unknown error`}`}}async function mE(e){let t=new Uint8Array(dE);for(let e=0;e<t.length;e+=1)t[e]=e*31+(e>>10)&255;let n=t.slice();try{let r=performance.now(),i=await e.run(`payload.encode`,{raw:t,compress:!0}),a=i.stored.byteLength,o=await e.run(`payload.decode`,{stored:i.stored,flags:i.flags,rawLength:i.rawLength,sha256:i.sha256,maxRawLength:dE}),s=performance.now()-r;if(!(o.byteLength===n.byteLength&&o.every((e,t)=>e===n[t])))return`Failed: the data came back different`;let c=e.mode===`worker`?`in the compute worker`:`in-thread (${e.reason||`no worker`})`;return`1 MiB to ${(a/1024).toFixed(1)} KiB and back in ${s.toFixed(0)} ms, ${c}`}catch(e){return`Failed: ${e instanceof Error?e.message:`unknown error`}`}}var hE=U(`<div class=sb-tools role=toolbar aria-label="Main toolbar"><span class=sb-tools-gap aria-hidden=true></span><span class=sb-tools-gap aria-hidden=true>`),gE=U(`<div class=sb-studio><main class=sb-main>`),_E=(e,t=JC)=>t.map(t=>QC(t,e.grid));function vE(e){return e instanceof Element?e instanceof HTMLElement&&(e.isContentEditable||[`INPUT`,`TEXTAREA`,`SELECT`].includes(e.tagName))?!0:e.closest(`[role="menu"],[role="listbox"],[role="dialog"],[role="alertdialog"]`)!==null:!1}function yE(e){let t=e.view??jS(),n=new Hl(t?.workerAccess?async()=>{let e=await MS(t);if(!e)throw Error(`Branespace is not connected.`);return e.createWorker(AS)}:void 0),r=new xS(n),i=GT(navigator.platform??``),[a,o]=w(),[s,c]=w(_E(r.scene())),[l,u]=w(JC.map(ZC)),[d,f]=w(3),[p,m]=w(),[h,g]=w(!0),[_,v]=w(`select`),[y,b]=w(),[x,S]=w(t?`Connecting to Branespace…`:void 0),[C,T]=w(`create`),E=HT(r,S),k=e=>{E.choose(e),e.kind===`create`&&T(`create`)},A,j=JC.map(()=>1),ee=e=>{for(let t of e)t.height>0&&(j[t.slot]=t.width/t.height)};D(M(r.status,()=>S(void 0),{defer:!0}));let te=()=>c(s().map(e=>QC(ew(e),r.scene().grid))),ne=(e,t)=>c(n=>n.map((n,r)=>r===e?t:n)),re=(e,t)=>u(n=>n.map((n,r)=>r===e?t:n)),ie=()=>l()[d()]??ZC(ew(s()[d()])),ae=e=>{E.interrupt(),r.dirty()?b({kind:`discard`,then:e}):e()},F={newScene:()=>ae(()=>{r.newDocument(),te()}),open:()=>ae(()=>{r.open().then(e=>{e&&te()})}),save:()=>{r.save()},saveAs:()=>{r.saveAs()},exportDescription:()=>{r.exportDescription()},sceneSettings:()=>b({kind:`scene`}),undo:()=>{E.interrupt()||r.undo()},redo:()=>{E.pointerTool().engaged()||r.redo()},hold:()=>{E.interrupt(),r.hold()},fetchHeld:()=>{E.interrupt(),r.fetchHeld()},deleteSelection:E.deleteSelection,selectAll:E.selectAll,selectNone:E.selectNone,selectInvert:E.selectInvert,selectByName:()=>{E.interrupt(),b({kind:`names`})},cloneSelection:E.cloneSelection,hideSelection:E.hideSelection,hideUnselected:E.hideUnselected,unhideAll:E.unhideAll,freezeSelection:E.freezeSelection,unfreezeAll:E.unfreezeAll,create:e=>k(E.creating()===e?{kind:`select`}:{kind:`create`,primitive:e}),toggleMaximize:()=>m(e=>e===void 0?d():void 0),toggleGrid:()=>g(e=>!e),zoomExtentsAll:()=>{let e=ow(r.scene());if(!e)return te();c(s().map((t,n)=>sw(t,e,j[n]??1)))},setActiveView:e=>ne(d(),$C(s()[d()],e)),toggleWireframe:()=>re(d(),{...ie(),wireframe:!ie().wireframe}),toggleEdgedFaces:()=>re(d(),{...ie(),edgedFaces:!ie().edgedFaces}),shortcuts:()=>b({kind:`shortcuts`}),systemCheck:()=>b({kind:`system`}),about:()=>b({kind:`about`})},oe=e=>{switch(e){case`open`:return F.open();case`save`:return F.save();case`save_as`:return F.saveAs();case`undo`:return F.undo();case`redo`:return F.redo();case`toggle_wireframe`:return F.toggleWireframe();case`toggle_edged_faces`:return F.toggleEdgedFaces();case`toggle_maximize`:return F.toggleMaximize();case`toggle_grid`:return F.toggleGrid();case`zoom_extents_all`:return F.zoomExtentsAll();case`tool_select`:return k({kind:`select`});case`tool_move`:return k({kind:`move`});case`tool_rotate`:return k({kind:`rotate`});case`tool_scale`:return k({kind:`scale`});case`toggle_snap`:return E.toggleSnap();case`toggle_angle_snap`:return E.toggleAngleSnap();case`constrain_x`:return E.constrain(`x`);case`constrain_y`:return E.constrain(`y`);case`constrain_z`:return E.constrain(`z`);case`constrain_xy`:return E.constrain(`xy`);case`clone`:return F.cloneSelection();case`delete`:return F.deleteSelection();case`select_all`:return F.selectAll();case`select_none`:return F.selectNone();case`select_invert`:return F.selectInvert();case`select_by_name`:return F.selectByName();case`cancel_tool`:if(E.interrupt())return;if(_()!==`select`)return v(`select`);E.creating()&&k({kind:`select`});return;default:return F.setActiveView(e.slice(5))}},se=e=>{let t=e.defaultPrevented;if(KT(e)===`F5`&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&e.preventDefault(),t||e.isComposing||y()||vE(e.target))return;let n=qT(e,i);n&&(e.preventDefault(),e.repeat||oe(n))};N(()=>{window.addEventListener(`keydown`,se);let e=()=>void 0,i=!1;(async()=>{let n=await MS(t);if(i)return;r.connect(n),o(n);let a=await kS(n);i?a():e=a})(),P(()=>{i=!0,window.removeEventListener(`keydown`,se),e(),n.dispose()})});let ce=O(()=>rE({busy:r.busy()!==void 0,canOpen:a()!==void 0&&r.can(`open`),canSave:a()!==void 0&&r.can(`save`),canExport:a()!==void 0&&r.can(`export`),gridVisible:h(),maximized:p()!==void 0,activeView:ew(s()[d()]),activeDisplay:ie(),undoLabel:r.undoLabel(),redoLabel:r.redoLabel(),hasObjects:r.scene().nodes.some(e=>e.type===`primitive`&&!e.hidden&&!e.frozen),hasSelection:r.selection().length>0,hasHidden:r.scene().nodes.some(e=>e.type===`primitive`&&e.hidden),canFetch:r.holding(),hasFrozen:r.scene().nodes.some(e=>e.type===`primitive`&&e.frozen),creating:E.creating(),mac:i},F)),le=()=>{let e=r.lastWrite();return r.fileName()??(e?.kind===`downloaded`?`${e.name} (downloaded copy)`:`${r.scene().name} (not saved yet)`)},ue=()=>[[`Open a scene`,JT(`open`,i)],[`Save`,JT(`save`,i)],[`Save As`,JT(`save_as`,i)],[`Undo`,JT(`undo`,i)],[`Redo`,JT(`redo`,i)],[`Select Object, Select and Move, Rotate, Scale`,`Q, W, E, R`],[`Snap to grid points, Angle Snap`,`S, A`],[`Restrict to X, Y, Z or the XY plane`,`F5, F6, F7, F8`],[`Move, rotate or scale a copy`,`Shift + drag`],[`Clone the selection`,JT(`clone`,i)],[`Delete the selection`,`Delete`],[`Select All, None, Invert`,[JT(`select_all`,i),JT(`select_none`,i),JT(`select_invert`,i)].join(`, `)],[`Select by Name`,`H`],[`Add to or take from the selection`,`${i?`⌘`:`Ctrl`} or Alt + click`],[`Square base while creating`,`${i?`⌘`:`Ctrl`} + drag`],[`Cancel creating or moving`,`Right-click or Esc`],[`Wireframe or shaded, active viewport`,`F3`],[`Edged Faces, active viewport`,`F4`],[`Maximize Viewport Toggle`,JT(`toggle_maximize`,i)],[`Show or hide the home grid`,`G`],[`Zoom Extents All`,`Z`],[`Top, Front, Left, Perspective, Bottom view`,`T, F, L, P, B`],[`Leave Pan View or Arc Rotate`,`Esc or right-click`],[`Zoom`,`Mouse wheel`],[`Pan`,`Middle-button drag`],[`Arc Rotate (Perspective)`,`Alt + middle-button drag`]].map(([e,t])=>({label:e,value:t??``})),de=()=>{let e=document.querySelector(`.sb-viewports`)?.getBoundingClientRect();return fE({view:a(),compute:n,renderer:A,viewport:{width:e?.width??0,height:e?.height??0},pixelRatio:window.devicePixelRatio||1})},fe=()=>b(void 0),pe=()=>{let e=r.selection().length;return e===0?`None Selected`:e===1?`1 Object Selected`:`${e} Objects Selected`},I=(e,t,n,r)=>B(Zn,{variant:`quiet`,size:`small`,class:`sb-tool-button`,title:t,get"aria-pressed"(){return n()},get"data-active"(){return n()?``:void 0},onClick:r,children:e}),me=(()=>{var e=hE(),t=e.firstChild,n=t.nextSibling;return W(e,()=>I(`Select`,`Select Object (Q)`,()=>E.mainTool().kind===`select`,()=>k({kind:`select`})),t),W(e,()=>I(`Move`,`Select and Move (W)`,()=>E.mainTool().kind===`move`,()=>k({kind:`move`})),t),W(e,()=>I(`Rotate`,`Select and Rotate (E)`,()=>E.mainTool().kind===`rotate`,()=>k({kind:`rotate`})),t),W(e,()=>I(`Scale`,`Select and Uniform Scale (R)`,()=>E.mainTool().kind===`scale`,()=>k({kind:`scale`})),t),W(e,()=>[`x`,`y`,`z`,`xy`].map((e,t)=>I(VT[e],e===`xy`?`Restrict to the view's XY plane (F8)`:`Restrict to ${VT[e]} (F${5+t})`,()=>E.constraint()===e,()=>E.constrain(e))),n),W(e,()=>I(`Snap`,`Snap to grid points (S)`,E.snapping,()=>E.toggleSnap()),null),W(e,()=>I(`Angle`,`Angle Snap, 5° steps (A)`,E.angleSnapping,()=>E.toggleAngleSnap()),null),e})();return(()=>{var e=gE(),t=e.firstChild;return W(e,B($T,{get menus(){return ce()},tools:me}),t),W(t,B(Qw,{get views(){return s()},get displays(){return l()},get scene(){return r.scene()},get selection(){return r.selection()},get grid(){return r.scene().grid},get gridVisible(){return h()},get active(){return d()},get maximized(){return p()},get tool(){return _()},get editTool(){return E.pointerTool()},get editMode(){return E.mainTool().kind},get region(){return E.region()},onEditIdleCancel:()=>{E.creating()&&k({kind:`select`})},onActivate:f,onView:ne,get onToggleMaximize(){return F.toggleMaximize},onTool:v,onViewType:(e,t)=>ne(e,$C(s()[e],t)),onDisplay:re,onLayout:ee,onRenderer:e=>{A=e},onStatus:S}),null),W(t,B(kC,{session:r,get tab(){return C()},onTab:T,get creating(){return E.creating()},get lastCreated(){return E.lastCreated()},onCreate:e=>k(e?{kind:`create`,primitive:e}:{kind:`select`}),get creationParams(){return E.paramsFor},get onCreationParams(){return E.setParams},get lengthRate(){return r.scene().grid.spacing/10}}),null),W(e,B(uE,{get selectionLabel(){return pe()},get status(){return x()??r.status()},get documentLabel(){return le()},get dirty(){return r.dirty()},get gridLabel(){return`Grid = ${Nx(r.scene().grid.spacing,r.scene().units)}`},get tool(){return _()},get maximized(){return p()!==void 0},onTool:v,get onZoomExtentsAll(){return F.zoomExtentsAll},get onToggleMaximize(){return F.toggleMaximize}}),null),W(e,B(Le,{get children(){return[B(Re,{get when(){return y()?.kind===`scene`},get children(){return B(Rx,{get initial(){return{name:r.scene().name,units:r.scene().units,grid:r.scene().grid}},onClose:fe,onApply:e=>{r.apply(`Scene Settings`,t=>Gx(t,e)),fe()}})}}),B(Re,{get when(){return y()?.kind===`names`},get children(){return B(Wx,{get selected(){return r.selection()},onClose:fe,get entries(){return r.scene().nodes.flatMap(e=>e.type===`primitive`&&!e.hidden&&!e.frozen?[{id:e.id,name:e.name,kind:Kb[e.kind].label}]:[])},onSelect:e=>{r.select(e),fe()}})}}),B(Re,{get when(){return y()?.kind===`system`},get children(){return B(ru,{run:de,onClose:fe})}}),B(Re,{get when(){return y()?.kind===`shortcuts`},get children(){return B(iu,{get rows(){return ue()},onClose:fe})}}),B(Re,{get when(){return y()?.kind===`about`},get children(){return B(au,{onClose:fe})}}),B(Re,{get when(){return y()?.kind===`discard`},get children(){return B(ou,{get documentLabel(){return le()},onClose:fe,onDiscard:()=>{let e=y();fe(),e?.kind===`discard`&&e.then()}})}})]}}),null),e})()}var bE=document.getElementById(`branespace-plugin-root`)??document.body.appendChild(document.createElement(`div`));bE.classList.add(`sb-root`),Xe(()=>B(yE,{}),bE)})();