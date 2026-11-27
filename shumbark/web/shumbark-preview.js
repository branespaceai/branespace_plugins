(function(){function e(){let e=globalThis.braneView;return typeof e==`object`&&e?e:void 0}var t=class extends Error{};async function n(e){return r(await e.request(`context.read`))}function r(e){if(!e||typeof e!=`object`||Array.isArray(e))throw new t(`The card did not receive a file.`);let n=e,{blob:r,name:i}=n;if(!(r instanceof Blob))throw new t(`The card did not receive a file.`);if(r.size>16777216)throw new t(`The file is larger than a card previews (16 MiB).`);if(typeof i!=`string`||!i.trim()||i.length>255||/[\\/]/.test(i))throw new t(`The card's file has no usable name.`);if(n.sizeBytes!==void 0&&n.sizeBytes!==r.size)throw new t(`The card's file is not the size the card says.`);let a=typeof n.mediaType==`string`&&n.mediaType.length<=127?n.mediaType:``,o=typeof n.capturedAt==`string`&&n.capturedAt.length<=64?n.capturedAt:void 0;return{name:i,mediaType:a,sizeBytes:r.size,...o?{capturedAt:o}:{},blob:r}}async function i(e,t=15e3){if(!e)return;let n,r=new Promise(e=>{n=setTimeout(()=>e(`timeout`),t)});try{return await Promise.race([e.ready.then(()=>`ready`),r])===`ready`?e:void 0}catch{return}finally{clearTimeout(n)}}var a=1e3,o=1001,s=1002,c=1003,l=1004,u=1005,d=1006,f=1007,p=1008,m=1009,h=1010,g=1011,_=1012,v=1013,y=1014,b=1015,x=1016,S=1017,C=1018,w=1020,T=35902,E=35899,D=1021,O=1022,k=1023,A=1026,ee=1027,te=1028,j=1029,M=1030,ne=1031,re=1033,ie=33776,ae=33777,oe=33778,se=33779,ce=35840,le=35841,ue=35842,N=35843,de=36196,fe=37492,pe=37496,me=37488,he=37489,ge=37490,_e=37491,ve=37808,ye=37809,be=37810,xe=37811,Se=37812,Ce=37813,we=37814,Te=37815,Ee=37816,De=37817,Oe=37818,ke=37819,Ae=37820,je=37821,Me=36492,Ne=36494,Pe=36495,P=36283,Fe=36284,Ie=36285,Le=36286,F=2300,Re=2301,I=2302,ze=2303,Be=2400,Ve=2401,He=2402,Ue=3200,We=`srgb`,Ge=`srgb-linear`,Ke=`linear`,qe=`srgb`,Je=7680,Ye=35044,Xe=2e3;function Ze(e){for(let t=e.length-1;t>=0;--t)if(e[t]>=65535)return!0;return!1}function Qe(e){return ArrayBuffer.isView(e)&&!(e instanceof DataView)}function $e(e){return document.createElementNS(`http://www.w3.org/1999/xhtml`,e)}function et(){let e=$e(`canvas`);return e.style.display=`block`,e}var tt={},nt=null;function rt(...e){let t=`THREE.`+e.shift();nt?nt(`log`,t,...e):console.log(t,...e)}function it(e){let t=e[0];if(typeof t==`string`&&t.startsWith(`TSL:`)){let t=e[1];t&&t.isStackTrace?e[0]+=` `+t.getLocation():e[1]=`Stack trace not available. Enable "THREE.Node.captureStackTrace" to capture stack traces.`}return e}function L(...e){e=it(e);let t=`THREE.`+e.shift();if(nt)nt(`warn`,t,...e);else{let n=e[0];n&&n.isStackTrace?console.warn(n.getError(t)):console.warn(t,...e)}}function R(...e){e=it(e);let t=`THREE.`+e.shift();if(nt)nt(`error`,t,...e);else{let n=e[0];n&&n.isStackTrace?console.error(n.getError(t)):console.error(t,...e)}}function at(...e){let t=e.join(` `);t in tt||(tt[t]=!0,L(...e))}function ot(e,t,n){return new Promise(function(r,i){function a(){switch(e.clientWaitSync(t,e.SYNC_FLUSH_COMMANDS_BIT,0)){case e.WAIT_FAILED:i();break;case e.TIMEOUT_EXPIRED:setTimeout(a,n);break;default:r()}}setTimeout(a,n)})}var st={0:1,2:6,4:7,3:5,1:0,6:2,7:4,5:3},ct=class{addEventListener(e,t){this._listeners===void 0&&(this._listeners={});let n=this._listeners;n[e]===void 0&&(n[e]=[]),n[e].indexOf(t)===-1&&n[e].push(t)}hasEventListener(e,t){let n=this._listeners;return n===void 0?!1:n[e]!==void 0&&n[e].indexOf(t)!==-1}removeEventListener(e,t){let n=this._listeners;if(n===void 0)return;let r=n[e];if(r!==void 0){let e=r.indexOf(t);e!==-1&&r.splice(e,1)}}dispatchEvent(e){let t=this._listeners;if(t===void 0)return;let n=t[e.type];if(n!==void 0){e.target=this;let t=n.slice(0);for(let n=0,r=t.length;n<r;n++)t[n].call(this,e);e.target=null}}},lt=`00.01.02.03.04.05.06.07.08.09.0a.0b.0c.0d.0e.0f.10.11.12.13.14.15.16.17.18.19.1a.1b.1c.1d.1e.1f.20.21.22.23.24.25.26.27.28.29.2a.2b.2c.2d.2e.2f.30.31.32.33.34.35.36.37.38.39.3a.3b.3c.3d.3e.3f.40.41.42.43.44.45.46.47.48.49.4a.4b.4c.4d.4e.4f.50.51.52.53.54.55.56.57.58.59.5a.5b.5c.5d.5e.5f.60.61.62.63.64.65.66.67.68.69.6a.6b.6c.6d.6e.6f.70.71.72.73.74.75.76.77.78.79.7a.7b.7c.7d.7e.7f.80.81.82.83.84.85.86.87.88.89.8a.8b.8c.8d.8e.8f.90.91.92.93.94.95.96.97.98.99.9a.9b.9c.9d.9e.9f.a0.a1.a2.a3.a4.a5.a6.a7.a8.a9.aa.ab.ac.ad.ae.af.b0.b1.b2.b3.b4.b5.b6.b7.b8.b9.ba.bb.bc.bd.be.bf.c0.c1.c2.c3.c4.c5.c6.c7.c8.c9.ca.cb.cc.cd.ce.cf.d0.d1.d2.d3.d4.d5.d6.d7.d8.d9.da.db.dc.dd.de.df.e0.e1.e2.e3.e4.e5.e6.e7.e8.e9.ea.eb.ec.ed.ee.ef.f0.f1.f2.f3.f4.f5.f6.f7.f8.f9.fa.fb.fc.fd.fe.ff`.split(`.`),ut=Math.PI/180,dt=180/Math.PI;function ft(){let e=Math.random()*4294967295|0,t=Math.random()*4294967295|0,n=Math.random()*4294967295|0,r=Math.random()*4294967295|0;return(lt[e&255]+lt[e>>8&255]+lt[e>>16&255]+lt[e>>24&255]+`-`+lt[t&255]+lt[t>>8&255]+`-`+lt[t>>16&15|64]+lt[t>>24&255]+`-`+lt[n&63|128]+lt[n>>8&255]+`-`+lt[n>>16&255]+lt[n>>24&255]+lt[r&255]+lt[r>>8&255]+lt[r>>16&255]+lt[r>>24&255]).toLowerCase()}function z(e,t,n){return Math.max(t,Math.min(n,e))}function pt(e,t){return(e%t+t)%t}function mt(e,t,n){return(1-n)*e+n*t}function ht(e,t){switch(t.constructor){case Float32Array:return e;case Uint32Array:return e/4294967295;case Uint16Array:return e/65535;case Uint8Array:return e/255;case Int32Array:return Math.max(e/2147483647,-1);case Int16Array:return Math.max(e/32767,-1);case Int8Array:return Math.max(e/127,-1);default:throw Error(`THREE.MathUtils: Invalid component type.`)}}function gt(e,t){switch(t.constructor){case Float32Array:return e;case Uint32Array:return Math.round(e*4294967295);case Uint16Array:return Math.round(e*65535);case Uint8Array:return Math.round(e*255);case Int32Array:return Math.round(e*2147483647);case Int16Array:return Math.round(e*32767);case Int8Array:return Math.round(e*127);default:throw Error(`THREE.MathUtils: Invalid component type.`)}}var B=class e{static{e.prototype.isVector2=!0}constructor(e=0,t=0){this.x=e,this.y=t}get width(){return this.x}set width(e){this.x=e}get height(){return this.y}set height(e){this.y=e}set(e,t){return this.x=e,this.y=t,this}setScalar(e){return this.x=e,this.y=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;default:throw Error(`THREE.Vector2: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;default:throw Error(`THREE.Vector2: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y)}copy(e){return this.x=e.x,this.y=e.y,this}add(e){return this.x+=e.x,this.y+=e.y,this}addScalar(e){return this.x+=e,this.y+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this}subScalar(e){return this.x-=e,this.y-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this}multiply(e){return this.x*=e.x,this.y*=e.y,this}multiplyScalar(e){return this.x*=e,this.y*=e,this}divide(e){return this.x/=e.x,this.y/=e.y,this}divideScalar(e){return this.multiplyScalar(1/e)}applyMatrix3(e){let t=this.x,n=this.y,r=e.elements;return this.x=r[0]*t+r[3]*n+r[6],this.y=r[1]*t+r[4]*n+r[7],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this}clamp(e,t){return this.x=z(this.x,e.x,t.x),this.y=z(this.y,e.y,t.y),this}clampScalar(e,t){return this.x=z(this.x,e,t),this.y=z(this.y,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(z(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this}negate(){return this.x=-this.x,this.y=-this.y,this}dot(e){return this.x*e.x+this.y*e.y}cross(e){return this.x*e.y-this.y*e.x}lengthSq(){return this.x*this.x+this.y*this.y}length(){return Math.sqrt(this.x*this.x+this.y*this.y)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)}normalize(){return this.divideScalar(this.length()||1)}angle(){return Math.atan2(-this.y,-this.x)+Math.PI}angleTo(e){let t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;let n=this.dot(e)/t;return Math.acos(z(n,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){let t=this.x-e.x,n=this.y-e.y;return t*t+n*n}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this}equals(e){return e.x===this.x&&e.y===this.y}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this}rotateAround(e,t){let n=Math.cos(t),r=Math.sin(t),i=this.x-e.x,a=this.y-e.y;return this.x=i*n-a*r+e.x,this.y=i*r+a*n+e.y,this}random(){return this.x=Math.random(),this.y=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y}},_t=class{constructor(e=0,t=0,n=0,r=1){this.isQuaternion=!0,this._x=e,this._y=t,this._z=n,this._w=r}static slerpFlat(e,t,n,r,i,a,o){let s=n[r+0],c=n[r+1],l=n[r+2],u=n[r+3],d=i[a+0],f=i[a+1],p=i[a+2],m=i[a+3];if(u!==m||s!==d||c!==f||l!==p){let e=s*d+c*f+l*p+u*m;e<0&&(d=-d,f=-f,p=-p,m=-m,e=-e);let t=1-o;if(e<.9995){let n=Math.acos(e),r=Math.sin(n);t=Math.sin(t*n)/r,o=Math.sin(o*n)/r,s=s*t+d*o,c=c*t+f*o,l=l*t+p*o,u=u*t+m*o}else{s=s*t+d*o,c=c*t+f*o,l=l*t+p*o,u=u*t+m*o;let e=1/Math.sqrt(s*s+c*c+l*l+u*u);s*=e,c*=e,l*=e,u*=e}}e[t]=s,e[t+1]=c,e[t+2]=l,e[t+3]=u}static multiplyQuaternionsFlat(e,t,n,r,i,a){let o=n[r],s=n[r+1],c=n[r+2],l=n[r+3],u=i[a],d=i[a+1],f=i[a+2],p=i[a+3];return e[t]=o*p+l*u+s*f-c*d,e[t+1]=s*p+l*d+c*u-o*f,e[t+2]=c*p+l*f+o*d-s*u,e[t+3]=l*p-o*u-s*d-c*f,e}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get w(){return this._w}set w(e){this._w=e,this._onChangeCallback()}set(e,t,n,r){return this._x=e,this._y=t,this._z=n,this._w=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._w)}copy(e){return this._x=e.x,this._y=e.y,this._z=e.z,this._w=e.w,this._onChangeCallback(),this}setFromEuler(e,t=!0){let n=e._x,r=e._y,i=e._z,a=e._order,o=Math.cos,s=Math.sin,c=o(n/2),l=o(r/2),u=o(i/2),d=s(n/2),f=s(r/2),p=s(i/2);switch(a){case`XYZ`:this._x=d*l*u+c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u-d*f*p;break;case`YXZ`:this._x=d*l*u+c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u+d*f*p;break;case`ZXY`:this._x=d*l*u-c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u-d*f*p;break;case`ZYX`:this._x=d*l*u-c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u+d*f*p;break;case`YZX`:this._x=d*l*u+c*f*p,this._y=c*f*u+d*l*p,this._z=c*l*p-d*f*u,this._w=c*l*u-d*f*p;break;case`XZY`:this._x=d*l*u-c*f*p,this._y=c*f*u-d*l*p,this._z=c*l*p+d*f*u,this._w=c*l*u+d*f*p;break;default:L(`Quaternion: .setFromEuler() encountered an unknown order: `+a)}return t===!0&&this._onChangeCallback(),this}setFromAxisAngle(e,t){let n=t/2,r=Math.sin(n);return this._x=e.x*r,this._y=e.y*r,this._z=e.z*r,this._w=Math.cos(n),this._onChangeCallback(),this}setFromRotationMatrix(e){let t=e.elements,n=t[0],r=t[4],i=t[8],a=t[1],o=t[5],s=t[9],c=t[2],l=t[6],u=t[10],d=n+o+u;if(d>0){let e=.5/Math.sqrt(d+1);this._w=.25/e,this._x=(l-s)*e,this._y=(i-c)*e,this._z=(a-r)*e}else if(n>o&&n>u){let e=2*Math.sqrt(1+n-o-u);this._w=(l-s)/e,this._x=.25*e,this._y=(r+a)/e,this._z=(i+c)/e}else if(o>u){let e=2*Math.sqrt(1+o-n-u);this._w=(i-c)/e,this._x=(r+a)/e,this._y=.25*e,this._z=(s+l)/e}else{let e=2*Math.sqrt(1+u-n-o);this._w=(a-r)/e,this._x=(i+c)/e,this._y=(s+l)/e,this._z=.25*e}return this._onChangeCallback(),this}setFromUnitVectors(e,t){let n=e.dot(t)+1;return n<1e-8?(n=0,Math.abs(e.x)>Math.abs(e.z)?(this._x=-e.y,this._y=e.x,this._z=0,this._w=n):(this._x=0,this._y=-e.z,this._z=e.y,this._w=n)):(this._x=e.y*t.z-e.z*t.y,this._y=e.z*t.x-e.x*t.z,this._z=e.x*t.y-e.y*t.x,this._w=n),this.normalize()}angleTo(e){return 2*Math.acos(Math.abs(z(this.dot(e),-1,1)))}rotateTowards(e,t){let n=this.angleTo(e);if(n===0)return this;let r=Math.min(1,t/n);return this.slerp(e,r),this}identity(){return this.set(0,0,0,1)}invert(){return this.conjugate()}conjugate(){return this._x*=-1,this._y*=-1,this._z*=-1,this._onChangeCallback(),this}dot(e){return this._x*e._x+this._y*e._y+this._z*e._z+this._w*e._w}lengthSq(){return this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w}length(){return Math.sqrt(this._x*this._x+this._y*this._y+this._z*this._z+this._w*this._w)}normalize(){let e=this.length();return e===0?(this._x=0,this._y=0,this._z=0,this._w=1):(e=1/e,this._x*=e,this._y*=e,this._z*=e,this._w*=e),this._onChangeCallback(),this}multiply(e){return this.multiplyQuaternions(this,e)}premultiply(e){return this.multiplyQuaternions(e,this)}multiplyQuaternions(e,t){let n=e._x,r=e._y,i=e._z,a=e._w,o=t._x,s=t._y,c=t._z,l=t._w;return this._x=n*l+a*o+r*c-i*s,this._y=r*l+a*s+i*o-n*c,this._z=i*l+a*c+n*s-r*o,this._w=a*l-n*o-r*s-i*c,this._onChangeCallback(),this}slerp(e,t){let n=e._x,r=e._y,i=e._z,a=e._w,o=this.dot(e);o<0&&(n=-n,r=-r,i=-i,a=-a,o=-o);let s=1-t;if(o<.9995){let e=Math.acos(o),c=Math.sin(e);s=Math.sin(s*e)/c,t=Math.sin(t*e)/c,this._x=this._x*s+n*t,this._y=this._y*s+r*t,this._z=this._z*s+i*t,this._w=this._w*s+a*t,this._onChangeCallback()}else this._x=this._x*s+n*t,this._y=this._y*s+r*t,this._z=this._z*s+i*t,this._w=this._w*s+a*t,this.normalize();return this}slerpQuaternions(e,t,n){return this.copy(e).slerp(t,n)}random(){let e=2*Math.PI*Math.random(),t=2*Math.PI*Math.random(),n=Math.random(),r=Math.sqrt(1-n),i=Math.sqrt(n);return this.set(r*Math.sin(e),r*Math.cos(e),i*Math.sin(t),i*Math.cos(t))}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._w===this._w}fromArray(e,t=0){return this._x=e[t],this._y=e[t+1],this._z=e[t+2],this._w=e[t+3],this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._w,e}fromBufferAttribute(e,t){return this._x=e.getX(t),this._y=e.getY(t),this._z=e.getZ(t),this._w=e.getW(t),this._onChangeCallback(),this}toJSON(){return this.toArray()}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._w}},V=class e{static{e.prototype.isVector3=!0}constructor(e=0,t=0,n=0){this.x=e,this.y=t,this.z=n}set(e,t,n){return n===void 0&&(n=this.z),this.x=e,this.y=t,this.z=n,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;default:throw Error(`THREE.Vector3: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;default:throw Error(`THREE.Vector3: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y,this.z)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this}multiplyVectors(e,t){return this.x=e.x*t.x,this.y=e.y*t.y,this.z=e.z*t.z,this}applyEuler(e){return this.applyQuaternion(yt.setFromEuler(e))}applyAxisAngle(e,t){return this.applyQuaternion(yt.setFromAxisAngle(e,t))}applyMatrix3(e){let t=this.x,n=this.y,r=this.z,i=e.elements;return this.x=i[0]*t+i[3]*n+i[6]*r,this.y=i[1]*t+i[4]*n+i[7]*r,this.z=i[2]*t+i[5]*n+i[8]*r,this}applyNormalMatrix(e){return this.applyMatrix3(e).normalize()}applyMatrix4(e){let t=this.x,n=this.y,r=this.z,i=e.elements,a=1/(i[3]*t+i[7]*n+i[11]*r+i[15]);return this.x=(i[0]*t+i[4]*n+i[8]*r+i[12])*a,this.y=(i[1]*t+i[5]*n+i[9]*r+i[13])*a,this.z=(i[2]*t+i[6]*n+i[10]*r+i[14])*a,this}applyQuaternion(e){let t=this.x,n=this.y,r=this.z,i=e.x,a=e.y,o=e.z,s=e.w,c=2*(a*r-o*n),l=2*(o*t-i*r),u=2*(i*n-a*t);return this.x=t+s*c+a*u-o*l,this.y=n+s*l+o*c-i*u,this.z=r+s*u+i*l-a*c,this}project(e){return this.applyMatrix4(e.matrixWorldInverse).applyMatrix4(e.projectionMatrix)}unproject(e){return this.applyMatrix4(e.projectionMatrixInverse).applyMatrix4(e.matrixWorld)}transformDirection(e){let t=this.x,n=this.y,r=this.z,i=e.elements;return this.x=i[0]*t+i[4]*n+i[8]*r,this.y=i[1]*t+i[5]*n+i[9]*r,this.z=i[2]*t+i[6]*n+i[10]*r,this.normalize()}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this}divideScalar(e){return this.multiplyScalar(1/e)}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this}clamp(e,t){return this.x=z(this.x,e.x,t.x),this.y=z(this.y,e.y,t.y),this.z=z(this.z,e.z,t.z),this}clampScalar(e,t){return this.x=z(this.x,e,t),this.y=z(this.y,e,t),this.z=z(this.z,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(z(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this.z=e.z+(t.z-e.z)*n,this}cross(e){return this.crossVectors(this,e)}crossVectors(e,t){let n=e.x,r=e.y,i=e.z,a=t.x,o=t.y,s=t.z;return this.x=r*s-i*o,this.y=i*a-n*s,this.z=n*o-r*a,this}projectOnVector(e){let t=e.lengthSq();if(t===0)return this.set(0,0,0);let n=e.dot(this)/t;return this.copy(e).multiplyScalar(n)}projectOnPlane(e){return vt.copy(this).projectOnVector(e),this.sub(vt)}reflect(e){return this.sub(vt.copy(e).multiplyScalar(2*this.dot(e)))}angleTo(e){let t=Math.sqrt(this.lengthSq()*e.lengthSq());if(t===0)return Math.PI/2;let n=this.dot(e)/t;return Math.acos(z(n,-1,1))}distanceTo(e){return Math.sqrt(this.distanceToSquared(e))}distanceToSquared(e){let t=this.x-e.x,n=this.y-e.y,r=this.z-e.z;return t*t+n*n+r*r}manhattanDistanceTo(e){return Math.abs(this.x-e.x)+Math.abs(this.y-e.y)+Math.abs(this.z-e.z)}setFromSpherical(e){return this.setFromSphericalCoords(e.radius,e.phi,e.theta)}setFromSphericalCoords(e,t,n){let r=Math.sin(t)*e;return this.x=r*Math.sin(n),this.y=Math.cos(t)*e,this.z=r*Math.cos(n),this}setFromCylindrical(e){return this.setFromCylindricalCoords(e.radius,e.theta,e.y)}setFromCylindricalCoords(e,t,n){return this.x=e*Math.sin(t),this.y=n,this.z=e*Math.cos(t),this}setFromMatrixPosition(e){let t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this}setFromMatrixScale(e){let t=this.setFromMatrixColumn(e,0).length(),n=this.setFromMatrixColumn(e,1).length(),r=this.setFromMatrixColumn(e,2).length();return this.x=t,this.y=n,this.z=r,this}setFromMatrixColumn(e,t){return this.fromArray(e.elements,t*4)}setFromMatrix3Column(e,t){return this.fromArray(e.elements,t*3)}setFromEuler(e){return this.x=e._x,this.y=e._y,this.z=e._z,this}setFromColor(e){return this.x=e.r,this.y=e.g,this.z=e.b,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this}randomDirection(){let e=Math.random()*Math.PI*2,t=Math.random()*2-1,n=Math.sqrt(1-t*t);return this.x=n*Math.cos(e),this.y=t,this.z=n*Math.sin(e),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z}},vt=new V,yt=new _t,H=class e{static{e.prototype.isMatrix3=!0}constructor(e,t,n,r,i,a,o,s,c){this.elements=[1,0,0,0,1,0,0,0,1],e!==void 0&&this.set(e,t,n,r,i,a,o,s,c)}set(e,t,n,r,i,a,o,s,c){let l=this.elements;return l[0]=e,l[1]=r,l[2]=o,l[3]=t,l[4]=i,l[5]=s,l[6]=n,l[7]=a,l[8]=c,this}identity(){return this.set(1,0,0,0,1,0,0,0,1),this}copy(e){let t=this.elements,n=e.elements;return t[0]=n[0],t[1]=n[1],t[2]=n[2],t[3]=n[3],t[4]=n[4],t[5]=n[5],t[6]=n[6],t[7]=n[7],t[8]=n[8],this}extractBasis(e,t,n){return e.setFromMatrix3Column(this,0),t.setFromMatrix3Column(this,1),n.setFromMatrix3Column(this,2),this}setFromMatrix4(e){let t=e.elements;return this.set(t[0],t[4],t[8],t[1],t[5],t[9],t[2],t[6],t[10]),this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){let n=e.elements,r=t.elements,i=this.elements,a=n[0],o=n[3],s=n[6],c=n[1],l=n[4],u=n[7],d=n[2],f=n[5],p=n[8],m=r[0],h=r[3],g=r[6],_=r[1],v=r[4],y=r[7],b=r[2],x=r[5],S=r[8];return i[0]=a*m+o*_+s*b,i[3]=a*h+o*v+s*x,i[6]=a*g+o*y+s*S,i[1]=c*m+l*_+u*b,i[4]=c*h+l*v+u*x,i[7]=c*g+l*y+u*S,i[2]=d*m+f*_+p*b,i[5]=d*h+f*v+p*x,i[8]=d*g+f*y+p*S,this}multiplyScalar(e){let t=this.elements;return t[0]*=e,t[3]*=e,t[6]*=e,t[1]*=e,t[4]*=e,t[7]*=e,t[2]*=e,t[5]*=e,t[8]*=e,this}determinant(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8];return t*a*l-t*o*c-n*i*l+n*o*s+r*i*c-r*a*s}invert(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8],u=l*a-o*c,d=o*s-l*i,f=c*i-a*s,p=t*u+n*d+r*f;if(p===0)return this.set(0,0,0,0,0,0,0,0,0);let m=1/p;return e[0]=u*m,e[1]=(r*c-l*n)*m,e[2]=(o*n-r*a)*m,e[3]=d*m,e[4]=(l*t-r*s)*m,e[5]=(r*i-o*t)*m,e[6]=f*m,e[7]=(n*s-c*t)*m,e[8]=(a*t-n*i)*m,this}transpose(){let e,t=this.elements;return e=t[1],t[1]=t[3],t[3]=e,e=t[2],t[2]=t[6],t[6]=e,e=t[5],t[5]=t[7],t[7]=e,this}getNormalMatrix(e){return this.setFromMatrix4(e).invert().transpose()}transposeIntoArray(e){let t=this.elements;return e[0]=t[0],e[1]=t[3],e[2]=t[6],e[3]=t[1],e[4]=t[4],e[5]=t[7],e[6]=t[2],e[7]=t[5],e[8]=t[8],this}setUvTransform(e,t,n,r,i,a,o){let s=Math.cos(i),c=Math.sin(i);return this.set(n*s,n*c,-n*(s*a+c*o)+a+e,-r*c,r*s,-r*(-c*a+s*o)+o+t,0,0,1),this}scale(e,t){return at(`Matrix3: .scale() is deprecated. Use .makeScale() instead.`),this.premultiply(bt.makeScale(e,t)),this}rotate(e){return at(`Matrix3: .rotate() is deprecated. Use .makeRotation() instead.`),this.premultiply(bt.makeRotation(-e)),this}translate(e,t){return at(`Matrix3: .translate() is deprecated. Use .makeTranslation() instead.`),this.premultiply(bt.makeTranslation(e,t)),this}makeTranslation(e,t){return e.isVector2?this.set(1,0,e.x,0,1,e.y,0,0,1):this.set(1,0,e,0,1,t,0,0,1),this}makeRotation(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,-n,0,n,t,0,0,0,1),this}makeScale(e,t){return this.set(e,0,0,0,t,0,0,0,1),this}equals(e){let t=this.elements,n=e.elements;for(let e=0;e<9;e++)if(t[e]!==n[e])return!1;return!0}fromArray(e,t=0){for(let n=0;n<9;n++)this.elements[n]=e[n+t];return this}toArray(e=[],t=0){let n=this.elements;return e[t]=n[0],e[t+1]=n[1],e[t+2]=n[2],e[t+3]=n[3],e[t+4]=n[4],e[t+5]=n[5],e[t+6]=n[6],e[t+7]=n[7],e[t+8]=n[8],e}clone(){return new this.constructor().fromArray(this.elements)}},bt=new H,xt=new H().set(.4123908,.3575843,.1804808,.212639,.7151687,.0721923,.0193308,.1191948,.9505322),St=new H().set(3.2409699,-1.5373832,-.4986108,-.9692436,1.8759675,.0415551,.0556301,-.203977,1.0569715);function Ct(){let e={enabled:!0,workingColorSpace:Ge,spaces:{},convert:function(e,t,n){return this.enabled===!1||t===n||!t||!n?e:(this.spaces[t].transfer===`srgb`&&(e.r=Tt(e.r),e.g=Tt(e.g),e.b=Tt(e.b)),this.spaces[t].primaries!==this.spaces[n].primaries&&(e.applyMatrix3(this.spaces[t].toXYZ),e.applyMatrix3(this.spaces[n].fromXYZ)),this.spaces[n].transfer===`srgb`&&(e.r=Et(e.r),e.g=Et(e.g),e.b=Et(e.b)),e)},workingToColorSpace:function(e,t){return this.convert(e,this.workingColorSpace,t)},colorSpaceToWorking:function(e,t){return this.convert(e,t,this.workingColorSpace)},getPrimaries:function(e){return this.spaces[e].primaries},getTransfer:function(e){return e===``?Ke:this.spaces[e].transfer},getToneMappingMode:function(e){return this.spaces[e].outputColorSpaceConfig.toneMappingMode||`standard`},getLuminanceCoefficients:function(e,t=this.workingColorSpace){return e.fromArray(this.spaces[t].luminanceCoefficients)},define:function(e){Object.assign(this.spaces,e)},_getMatrix:function(e,t,n){return e.copy(this.spaces[t].toXYZ).multiply(this.spaces[n].fromXYZ)},_getDrawingBufferColorSpace:function(e){return this.spaces[e].outputColorSpaceConfig.drawingBufferColorSpace},_getUnpackColorSpace:function(e=this.workingColorSpace){return this.spaces[e].workingColorSpaceConfig.unpackColorSpace},fromWorkingColorSpace:function(t,n){return at(`ColorManagement: .fromWorkingColorSpace() has been renamed to .workingToColorSpace().`),e.workingToColorSpace(t,n)},toWorkingColorSpace:function(t,n){return at(`ColorManagement: .toWorkingColorSpace() has been renamed to .colorSpaceToWorking().`),e.colorSpaceToWorking(t,n)}},t=[.64,.33,.3,.6,.15,.06],n=[.2126,.7152,.0722],r=[.3127,.329];return e.define({[Ge]:{primaries:t,whitePoint:r,transfer:Ke,toXYZ:xt,fromXYZ:St,luminanceCoefficients:n,workingColorSpaceConfig:{unpackColorSpace:We},outputColorSpaceConfig:{drawingBufferColorSpace:We}},[We]:{primaries:t,whitePoint:r,transfer:qe,toXYZ:xt,fromXYZ:St,luminanceCoefficients:n,outputColorSpaceConfig:{drawingBufferColorSpace:We}}}),e}var wt=Ct();function Tt(e){return e<.04045?e*.0773993808:(e*.9478672986+.0521327014)**2.4}function Et(e){return e<.0031308?e*12.92:1.055*e**.41666-.055}var Dt,Ot=class{static getDataURL(e,t=`image/png`){if(/^data:/i.test(e.src)||typeof HTMLCanvasElement>`u`)return e.src;let n;if(e instanceof HTMLCanvasElement)n=e;else{Dt===void 0&&(Dt=$e(`canvas`)),Dt.width=e.width,Dt.height=e.height;let t=Dt.getContext(`2d`);e instanceof ImageData?t.putImageData(e,0,0):t.drawImage(e,0,0,e.width,e.height),n=Dt}return n.toDataURL(t)}static sRGBToLinear(e){if(typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap){let t=$e(`canvas`);t.width=e.width,t.height=e.height;let n=t.getContext(`2d`);n.drawImage(e,0,0,e.width,e.height);let r=n.getImageData(0,0,e.width,e.height),i=r.data;for(let e=0;e<i.length;e++)i[e]=Tt(i[e]/255)*255;return n.putImageData(r,0,0),t}else if(e.data){let t=e.data.slice(0);for(let e=0;e<t.length;e++)t instanceof Uint8Array||t instanceof Uint8ClampedArray?t[e]=Math.floor(Tt(t[e]/255)*255):t[e]=Tt(t[e]);return{data:t,width:e.width,height:e.height}}else return L(`ImageUtils.sRGBToLinear(): Unsupported image type. No color space conversion applied.`),e}},kt=0,At=class{constructor(e=null){this.isSource=!0,Object.defineProperty(this,"id",{value:kt++}),this.uuid=ft(),this.data=e,this.dataReady=!0,this.version=0}getSize(e){let t=this.data;return typeof HTMLVideoElement<`u`&&t instanceof HTMLVideoElement?e.set(t.videoWidth,t.videoHeight,0):typeof VideoFrame<`u`&&t instanceof VideoFrame?e.set(t.displayWidth,t.displayHeight,0):t===null?e.set(0,0,0):e.set(t.width,t.height,t.depth||0),e}set needsUpdate(e){e===!0&&this.version++}toJSON(e){let t=e===void 0||typeof e==`string`;if(!t&&e.images[this.uuid]!==void 0)return e.images[this.uuid];let n={uuid:this.uuid,url:``},r=this.data;if(r!==null){let e;if(Array.isArray(r)){e=[];for(let t=0,n=r.length;t<n;t++)r[t].isDataTexture?e.push(jt(r[t].image)):e.push(jt(r[t]))}else e=jt(r);n.url=e}return t||(e.images[this.uuid]=n),n}};function jt(e){return typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap?Ot.getDataURL(e):e.data?{data:Array.from(e.data),width:e.width,height:e.height,type:e.data.constructor.name}:(L(`Texture: Unable to serialize Texture.`),{})}var Mt=0,Nt=new V,Pt=class e extends ct{constructor(t=e.DEFAULT_IMAGE,n=e.DEFAULT_MAPPING,r=o,i=o,a=d,s=p,c=k,l=m,u=e.DEFAULT_ANISOTROPY,f=``){super(),this.isTexture=!0,Object.defineProperty(this,"id",{value:Mt++}),this.uuid=ft(),this.name=``,this.source=new At(t),this.mipmaps=[],this.mapping=n,this.channel=0,this.wrapS=r,this.wrapT=i,this.magFilter=a,this.minFilter=s,this.anisotropy=u,this.format=c,this.internalFormat=null,this.type=l,this.offset=new B(0,0),this.repeat=new B(1,1),this.center=new B(0,0),this.rotation=0,this.matrixAutoUpdate=!0,this.matrix=new H,this.generateMipmaps=!0,this.premultiplyAlpha=!1,this.flipY=!0,this.unpackAlignment=4,this.colorSpace=f,this.userData={},this.updateRanges=[],this.version=0,this.onUpdate=null,this.renderTarget=null,this.isRenderTargetTexture=!1,this.isArrayTexture=!!(t&&t.depth&&t.depth>1),this.pmremVersion=0,this.normalized=!1}get width(){return this.source.getSize(Nt).x}get height(){return this.source.getSize(Nt).y}get depth(){return this.source.getSize(Nt).z}get image(){return this.source.data}set image(e){this.source.data=e}updateMatrix(){this.matrix.setUvTransform(this.offset.x,this.offset.y,this.repeat.x,this.repeat.y,this.rotation,this.center.x,this.center.y)}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}clone(){return new this.constructor().copy(this)}copy(e){return this.name=e.name,this.source=e.source,this.mipmaps=e.mipmaps.slice(0),this.mapping=e.mapping,this.channel=e.channel,this.wrapS=e.wrapS,this.wrapT=e.wrapT,this.magFilter=e.magFilter,this.minFilter=e.minFilter,this.anisotropy=e.anisotropy,this.format=e.format,this.internalFormat=e.internalFormat,this.type=e.type,this.normalized=e.normalized,this.offset.copy(e.offset),this.repeat.copy(e.repeat),this.center.copy(e.center),this.rotation=e.rotation,this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrix.copy(e.matrix),this.generateMipmaps=e.generateMipmaps,this.premultiplyAlpha=e.premultiplyAlpha,this.flipY=e.flipY,this.unpackAlignment=e.unpackAlignment,this.colorSpace=e.colorSpace,this.renderTarget=e.renderTarget,this.isRenderTargetTexture=e.isRenderTargetTexture,this.isArrayTexture=e.isArrayTexture,this.userData=JSON.parse(JSON.stringify(e.userData)),this.needsUpdate=!0,this}setValues(e){for(let t in e){let n=e[t];if(n===void 0){L(`Texture.setValues(): parameter '${t}' has value of undefined.`);continue}let r=this[t];if(r===void 0){L(`Texture.setValues(): property '${t}' does not exist.`);continue}r&&n&&r.isVector2&&n.isVector2||r&&n&&r.isVector3&&n.isVector3||r&&n&&r.isMatrix3&&n.isMatrix3?r.copy(n):this[t]=n}}toJSON(e){let t=e===void 0||typeof e==`string`;if(!t&&e.textures[this.uuid]!==void 0)return e.textures[this.uuid];let n={metadata:{version:4.7,type:`Texture`,generator:`Texture.toJSON`},uuid:this.uuid,name:this.name,image:this.source.toJSON(e).uuid,mapping:this.mapping,channel:this.channel,repeat:[this.repeat.x,this.repeat.y],offset:[this.offset.x,this.offset.y],center:[this.center.x,this.center.y],rotation:this.rotation,wrap:[this.wrapS,this.wrapT],format:this.format,internalFormat:this.internalFormat,type:this.type,normalized:this.normalized,colorSpace:this.colorSpace,minFilter:this.minFilter,magFilter:this.magFilter,anisotropy:this.anisotropy,flipY:this.flipY,generateMipmaps:this.generateMipmaps,premultiplyAlpha:this.premultiplyAlpha,unpackAlignment:this.unpackAlignment};return Object.keys(this.userData).length>0&&(n.userData=this.userData),t||(e.textures[this.uuid]=n),n}dispose(){this.dispatchEvent({type:`dispose`})}transformUv(e){if(this.mapping!==300)return e;if(e.applyMatrix3(this.matrix),e.x<0||e.x>1)switch(this.wrapS){case a:e.x-=Math.floor(e.x);break;case o:e.x=e.x<0?0:1;break;case s:Math.abs(Math.floor(e.x)%2)===1?e.x=Math.ceil(e.x)-e.x:e.x-=Math.floor(e.x);break}if(e.y<0||e.y>1)switch(this.wrapT){case a:e.y-=Math.floor(e.y);break;case o:e.y=e.y<0?0:1;break;case s:Math.abs(Math.floor(e.y)%2)===1?e.y=Math.ceil(e.y)-e.y:e.y-=Math.floor(e.y);break}return this.flipY&&(e.y=1-e.y),e}set needsUpdate(e){e===!0&&(this.version++,this.source.needsUpdate=!0)}set needsPMREMUpdate(e){e===!0&&this.pmremVersion++}};Pt.DEFAULT_IMAGE=null,Pt.DEFAULT_MAPPING=300,Pt.DEFAULT_ANISOTROPY=1;var Ft=class e{static{e.prototype.isVector4=!0}constructor(e=0,t=0,n=0,r=1){this.x=e,this.y=t,this.z=n,this.w=r}get width(){return this.z}set width(e){this.z=e}get height(){return this.w}set height(e){this.w=e}set(e,t,n,r){return this.x=e,this.y=t,this.z=n,this.w=r,this}setScalar(e){return this.x=e,this.y=e,this.z=e,this.w=e,this}setX(e){return this.x=e,this}setY(e){return this.y=e,this}setZ(e){return this.z=e,this}setW(e){return this.w=e,this}setComponent(e,t){switch(e){case 0:this.x=t;break;case 1:this.y=t;break;case 2:this.z=t;break;case 3:this.w=t;break;default:throw Error(`THREE.Vector4: index is out of range: `+e)}return this}getComponent(e){switch(e){case 0:return this.x;case 1:return this.y;case 2:return this.z;case 3:return this.w;default:throw Error(`THREE.Vector4: index is out of range: `+e)}}clone(){return new this.constructor(this.x,this.y,this.z,this.w)}copy(e){return this.x=e.x,this.y=e.y,this.z=e.z,this.w=e.w===void 0?1:e.w,this}add(e){return this.x+=e.x,this.y+=e.y,this.z+=e.z,this.w+=e.w,this}addScalar(e){return this.x+=e,this.y+=e,this.z+=e,this.w+=e,this}addVectors(e,t){return this.x=e.x+t.x,this.y=e.y+t.y,this.z=e.z+t.z,this.w=e.w+t.w,this}addScaledVector(e,t){return this.x+=e.x*t,this.y+=e.y*t,this.z+=e.z*t,this.w+=e.w*t,this}sub(e){return this.x-=e.x,this.y-=e.y,this.z-=e.z,this.w-=e.w,this}subScalar(e){return this.x-=e,this.y-=e,this.z-=e,this.w-=e,this}subVectors(e,t){return this.x=e.x-t.x,this.y=e.y-t.y,this.z=e.z-t.z,this.w=e.w-t.w,this}multiply(e){return this.x*=e.x,this.y*=e.y,this.z*=e.z,this.w*=e.w,this}multiplyScalar(e){return this.x*=e,this.y*=e,this.z*=e,this.w*=e,this}applyMatrix4(e){let t=this.x,n=this.y,r=this.z,i=this.w,a=e.elements;return this.x=a[0]*t+a[4]*n+a[8]*r+a[12]*i,this.y=a[1]*t+a[5]*n+a[9]*r+a[13]*i,this.z=a[2]*t+a[6]*n+a[10]*r+a[14]*i,this.w=a[3]*t+a[7]*n+a[11]*r+a[15]*i,this}divide(e){return this.x/=e.x,this.y/=e.y,this.z/=e.z,this.w/=e.w,this}divideScalar(e){return this.multiplyScalar(1/e)}setAxisAngleFromQuaternion(e){this.w=2*Math.acos(e.w);let t=Math.sqrt(1-e.w*e.w);return t<1e-4?(this.x=1,this.y=0,this.z=0):(this.x=e.x/t,this.y=e.y/t,this.z=e.z/t),this}setAxisAngleFromRotationMatrix(e){let t,n,r,i,a=.01,o=.1,s=e.elements,c=s[0],l=s[4],u=s[8],d=s[1],f=s[5],p=s[9],m=s[2],h=s[6],g=s[10];if(Math.abs(l-d)<a&&Math.abs(u-m)<a&&Math.abs(p-h)<a){if(Math.abs(l+d)<o&&Math.abs(u+m)<o&&Math.abs(p+h)<o&&Math.abs(c+f+g-3)<o)return this.set(1,0,0,0),this;t=Math.PI;let e=(c+1)/2,s=(f+1)/2,_=(g+1)/2,v=(l+d)/4,y=(u+m)/4,b=(p+h)/4;return e>s&&e>_?e<a?(n=0,r=.707106781,i=.707106781):(n=Math.sqrt(e),r=v/n,i=y/n):s>_?s<a?(n=.707106781,r=0,i=.707106781):(r=Math.sqrt(s),n=v/r,i=b/r):_<a?(n=.707106781,r=.707106781,i=0):(i=Math.sqrt(_),n=y/i,r=b/i),this.set(n,r,i,t),this}let _=Math.sqrt((h-p)*(h-p)+(u-m)*(u-m)+(d-l)*(d-l));return Math.abs(_)<.001&&(_=1),this.x=(h-p)/_,this.y=(u-m)/_,this.z=(d-l)/_,this.w=Math.acos((c+f+g-1)/2),this}setFromMatrixPosition(e){let t=e.elements;return this.x=t[12],this.y=t[13],this.z=t[14],this.w=t[15],this}min(e){return this.x=Math.min(this.x,e.x),this.y=Math.min(this.y,e.y),this.z=Math.min(this.z,e.z),this.w=Math.min(this.w,e.w),this}max(e){return this.x=Math.max(this.x,e.x),this.y=Math.max(this.y,e.y),this.z=Math.max(this.z,e.z),this.w=Math.max(this.w,e.w),this}clamp(e,t){return this.x=z(this.x,e.x,t.x),this.y=z(this.y,e.y,t.y),this.z=z(this.z,e.z,t.z),this.w=z(this.w,e.w,t.w),this}clampScalar(e,t){return this.x=z(this.x,e,t),this.y=z(this.y,e,t),this.z=z(this.z,e,t),this.w=z(this.w,e,t),this}clampLength(e,t){let n=this.length();return this.divideScalar(n||1).multiplyScalar(z(n,e,t))}floor(){return this.x=Math.floor(this.x),this.y=Math.floor(this.y),this.z=Math.floor(this.z),this.w=Math.floor(this.w),this}ceil(){return this.x=Math.ceil(this.x),this.y=Math.ceil(this.y),this.z=Math.ceil(this.z),this.w=Math.ceil(this.w),this}round(){return this.x=Math.round(this.x),this.y=Math.round(this.y),this.z=Math.round(this.z),this.w=Math.round(this.w),this}roundToZero(){return this.x=Math.trunc(this.x),this.y=Math.trunc(this.y),this.z=Math.trunc(this.z),this.w=Math.trunc(this.w),this}negate(){return this.x=-this.x,this.y=-this.y,this.z=-this.z,this.w=-this.w,this}dot(e){return this.x*e.x+this.y*e.y+this.z*e.z+this.w*e.w}lengthSq(){return this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w}length(){return Math.sqrt(this.x*this.x+this.y*this.y+this.z*this.z+this.w*this.w)}manhattanLength(){return Math.abs(this.x)+Math.abs(this.y)+Math.abs(this.z)+Math.abs(this.w)}normalize(){return this.divideScalar(this.length()||1)}setLength(e){return this.normalize().multiplyScalar(e)}lerp(e,t){return this.x+=(e.x-this.x)*t,this.y+=(e.y-this.y)*t,this.z+=(e.z-this.z)*t,this.w+=(e.w-this.w)*t,this}lerpVectors(e,t,n){return this.x=e.x+(t.x-e.x)*n,this.y=e.y+(t.y-e.y)*n,this.z=e.z+(t.z-e.z)*n,this.w=e.w+(t.w-e.w)*n,this}equals(e){return e.x===this.x&&e.y===this.y&&e.z===this.z&&e.w===this.w}fromArray(e,t=0){return this.x=e[t],this.y=e[t+1],this.z=e[t+2],this.w=e[t+3],this}toArray(e=[],t=0){return e[t]=this.x,e[t+1]=this.y,e[t+2]=this.z,e[t+3]=this.w,e}fromBufferAttribute(e,t){return this.x=e.getX(t),this.y=e.getY(t),this.z=e.getZ(t),this.w=e.getW(t),this}random(){return this.x=Math.random(),this.y=Math.random(),this.z=Math.random(),this.w=Math.random(),this}*[Symbol.iterator](){yield this.x,yield this.y,yield this.z,yield this.w}},It=class extends ct{constructor(e=1,t=1,n={}){super(),n=Object.assign({generateMipmaps:!1,internalFormat:null,minFilter:d,depthBuffer:!0,stencilBuffer:!1,resolveDepthBuffer:!0,resolveStencilBuffer:!0,depthTexture:null,samples:0,count:1,depth:1,multiview:!1,useArrayDepthTexture:!1},n),this.isRenderTarget=!0,this.width=e,this.height=t,this.depth=n.depth,this.scissor=new Ft(0,0,e,t),this.scissorTest=!1,this.viewport=new Ft(0,0,e,t),this.textures=[];let r=new Pt({width:e,height:t,depth:n.depth}),i=n.count;for(let e=0;e<i;e++)this.textures[e]=r.clone(),this.textures[e].isRenderTargetTexture=!0,this.textures[e].renderTarget=this;this._setTextureOptions(n),this.depthBuffer=n.depthBuffer,this.stencilBuffer=n.stencilBuffer,this.resolveDepthBuffer=n.resolveDepthBuffer,this.resolveStencilBuffer=n.resolveStencilBuffer,this._depthTexture=null,this.depthTexture=n.depthTexture,this.samples=n.samples,this.multiview=n.multiview,this.useArrayDepthTexture=n.useArrayDepthTexture}_setTextureOptions(e={}){let t={minFilter:d,generateMipmaps:!1,flipY:!1,internalFormat:null};e.mapping!==void 0&&(t.mapping=e.mapping),e.wrapS!==void 0&&(t.wrapS=e.wrapS),e.wrapT!==void 0&&(t.wrapT=e.wrapT),e.wrapR!==void 0&&(t.wrapR=e.wrapR),e.magFilter!==void 0&&(t.magFilter=e.magFilter),e.minFilter!==void 0&&(t.minFilter=e.minFilter),e.format!==void 0&&(t.format=e.format),e.type!==void 0&&(t.type=e.type),e.anisotropy!==void 0&&(t.anisotropy=e.anisotropy),e.colorSpace!==void 0&&(t.colorSpace=e.colorSpace),e.flipY!==void 0&&(t.flipY=e.flipY),e.generateMipmaps!==void 0&&(t.generateMipmaps=e.generateMipmaps),e.internalFormat!==void 0&&(t.internalFormat=e.internalFormat);for(let e=0;e<this.textures.length;e++)this.textures[e].setValues(t)}get texture(){return this.textures[0]}set texture(e){this.textures[0]=e}set depthTexture(e){this._depthTexture!==null&&(this._depthTexture.renderTarget=null),e!==null&&(e.renderTarget=this),this._depthTexture=e}get depthTexture(){return this._depthTexture}setSize(e,t,n=1){if(this.width!==e||this.height!==t||this.depth!==n){this.width=e,this.height=t,this.depth=n;for(let r=0,i=this.textures.length;r<i;r++)this.textures[r].image.width=e,this.textures[r].image.height=t,this.textures[r].image.depth=n,this.textures[r].isData3DTexture!==!0&&(this.textures[r].isArrayTexture=this.textures[r].image.depth>1);this.dispose()}this.viewport.set(0,0,e,t),this.scissor.set(0,0,e,t)}clone(){return new this.constructor().copy(this)}copy(e){this.width=e.width,this.height=e.height,this.depth=e.depth,this.scissor.copy(e.scissor),this.scissorTest=e.scissorTest,this.viewport.copy(e.viewport),this.textures.length=0;for(let t=0,n=e.textures.length;t<n;t++){this.textures[t]=e.textures[t].clone(),this.textures[t].isRenderTargetTexture=!0,this.textures[t].renderTarget=this;let n=Object.assign({},e.textures[t].image);this.textures[t].source=new At(n)}return this.depthBuffer=e.depthBuffer,this.stencilBuffer=e.stencilBuffer,this.resolveDepthBuffer=e.resolveDepthBuffer,this.resolveStencilBuffer=e.resolveStencilBuffer,e.depthTexture!==null&&(this.depthTexture=e.depthTexture.clone()),this.samples=e.samples,this.multiview=e.multiview,this.useArrayDepthTexture=e.useArrayDepthTexture,this}dispose(){this.dispatchEvent({type:`dispose`})}},Lt=class extends It{constructor(e=1,t=1,n={}){super(e,t,n),this.isWebGLRenderTarget=!0}},Rt=class extends Pt{constructor(e=null,t=1,n=1,r=1){super(null),this.isDataArrayTexture=!0,this.image={data:e,width:t,height:n,depth:r},this.magFilter=c,this.minFilter=c,this.wrapR=o,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1,this.layerUpdates=new Set}addLayerUpdate(e){this.layerUpdates.add(e)}clearLayerUpdates(){this.layerUpdates.clear()}},zt=class extends Pt{constructor(e=null,t=1,n=1,r=1){super(null),this.isData3DTexture=!0,this.image={data:e,width:t,height:n,depth:r},this.magFilter=c,this.minFilter=c,this.wrapR=o,this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}},U=class e{static{e.prototype.isMatrix4=!0}constructor(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h){this.elements=[1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1],e!==void 0&&this.set(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h)}set(e,t,n,r,i,a,o,s,c,l,u,d,f,p,m,h){let g=this.elements;return g[0]=e,g[4]=t,g[8]=n,g[12]=r,g[1]=i,g[5]=a,g[9]=o,g[13]=s,g[2]=c,g[6]=l,g[10]=u,g[14]=d,g[3]=f,g[7]=p,g[11]=m,g[15]=h,this}identity(){return this.set(1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1),this}clone(){return new e().fromArray(this.elements)}copy(e){let t=this.elements,n=e.elements;return t[0]=n[0],t[1]=n[1],t[2]=n[2],t[3]=n[3],t[4]=n[4],t[5]=n[5],t[6]=n[6],t[7]=n[7],t[8]=n[8],t[9]=n[9],t[10]=n[10],t[11]=n[11],t[12]=n[12],t[13]=n[13],t[14]=n[14],t[15]=n[15],this}copyPosition(e){let t=this.elements,n=e.elements;return t[12]=n[12],t[13]=n[13],t[14]=n[14],this}setFromMatrix3(e){let t=e.elements;return this.set(t[0],t[3],t[6],0,t[1],t[4],t[7],0,t[2],t[5],t[8],0,0,0,0,1),this}extractBasis(e,t,n){return this.determinantAffine()===0?(e.set(1,0,0),t.set(0,1,0),n.set(0,0,1),this):(e.setFromMatrixColumn(this,0),t.setFromMatrixColumn(this,1),n.setFromMatrixColumn(this,2),this)}makeBasis(e,t,n){return this.set(e.x,t.x,n.x,0,e.y,t.y,n.y,0,e.z,t.z,n.z,0,0,0,0,1),this}extractRotation(e){if(e.determinantAffine()===0)return this.identity();let t=this.elements,n=e.elements,r=1/Bt.setFromMatrixColumn(e,0).length(),i=1/Bt.setFromMatrixColumn(e,1).length(),a=1/Bt.setFromMatrixColumn(e,2).length();return t[0]=n[0]*r,t[1]=n[1]*r,t[2]=n[2]*r,t[3]=0,t[4]=n[4]*i,t[5]=n[5]*i,t[6]=n[6]*i,t[7]=0,t[8]=n[8]*a,t[9]=n[9]*a,t[10]=n[10]*a,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromEuler(e){let t=this.elements,n=e.x,r=e.y,i=e.z,a=Math.cos(n),o=Math.sin(n),s=Math.cos(r),c=Math.sin(r),l=Math.cos(i),u=Math.sin(i);if(e.order===`XYZ`){let e=a*l,n=a*u,r=o*l,i=o*u;t[0]=s*l,t[4]=-s*u,t[8]=c,t[1]=n+r*c,t[5]=e-i*c,t[9]=-o*s,t[2]=i-e*c,t[6]=r+n*c,t[10]=a*s}else if(e.order===`YXZ`){let e=s*l,n=s*u,r=c*l,i=c*u;t[0]=e+i*o,t[4]=r*o-n,t[8]=a*c,t[1]=a*u,t[5]=a*l,t[9]=-o,t[2]=n*o-r,t[6]=i+e*o,t[10]=a*s}else if(e.order===`ZXY`){let e=s*l,n=s*u,r=c*l,i=c*u;t[0]=e-i*o,t[4]=-a*u,t[8]=r+n*o,t[1]=n+r*o,t[5]=a*l,t[9]=i-e*o,t[2]=-a*c,t[6]=o,t[10]=a*s}else if(e.order===`ZYX`){let e=a*l,n=a*u,r=o*l,i=o*u;t[0]=s*l,t[4]=r*c-n,t[8]=e*c+i,t[1]=s*u,t[5]=i*c+e,t[9]=n*c-r,t[2]=-c,t[6]=o*s,t[10]=a*s}else if(e.order===`YZX`){let e=a*s,n=a*c,r=o*s,i=o*c;t[0]=s*l,t[4]=i-e*u,t[8]=r*u+n,t[1]=u,t[5]=a*l,t[9]=-o*l,t[2]=-c*l,t[6]=n*u+r,t[10]=e-i*u}else if(e.order===`XZY`){let e=a*s,n=a*c,r=o*s,i=o*c;t[0]=s*l,t[4]=-u,t[8]=c*l,t[1]=e*u+i,t[5]=a*l,t[9]=n*u-r,t[2]=r*u-n,t[6]=o*l,t[10]=i*u+e}return t[3]=0,t[7]=0,t[11]=0,t[12]=0,t[13]=0,t[14]=0,t[15]=1,this}makeRotationFromQuaternion(e){return this.compose(Ht,e,Ut)}lookAt(e,t,n){let r=this.elements;return Kt.subVectors(e,t),Kt.lengthSq()===0&&(Kt.z=1),Kt.normalize(),Wt.crossVectors(n,Kt),Wt.lengthSq()===0&&(Math.abs(n.z)===1?Kt.x+=1e-4:Kt.z+=1e-4,Kt.normalize(),Wt.crossVectors(n,Kt)),Wt.normalize(),Gt.crossVectors(Kt,Wt),r[0]=Wt.x,r[4]=Gt.x,r[8]=Kt.x,r[1]=Wt.y,r[5]=Gt.y,r[9]=Kt.y,r[2]=Wt.z,r[6]=Gt.z,r[10]=Kt.z,this}multiply(e){return this.multiplyMatrices(this,e)}premultiply(e){return this.multiplyMatrices(e,this)}multiplyMatrices(e,t){let n=e.elements,r=t.elements,i=this.elements,a=n[0],o=n[4],s=n[8],c=n[12],l=n[1],u=n[5],d=n[9],f=n[13],p=n[2],m=n[6],h=n[10],g=n[14],_=n[3],v=n[7],y=n[11],b=n[15],x=r[0],S=r[4],C=r[8],w=r[12],T=r[1],E=r[5],D=r[9],O=r[13],k=r[2],A=r[6],ee=r[10],te=r[14],j=r[3],M=r[7],ne=r[11],re=r[15];return i[0]=a*x+o*T+s*k+c*j,i[4]=a*S+o*E+s*A+c*M,i[8]=a*C+o*D+s*ee+c*ne,i[12]=a*w+o*O+s*te+c*re,i[1]=l*x+u*T+d*k+f*j,i[5]=l*S+u*E+d*A+f*M,i[9]=l*C+u*D+d*ee+f*ne,i[13]=l*w+u*O+d*te+f*re,i[2]=p*x+m*T+h*k+g*j,i[6]=p*S+m*E+h*A+g*M,i[10]=p*C+m*D+h*ee+g*ne,i[14]=p*w+m*O+h*te+g*re,i[3]=_*x+v*T+y*k+b*j,i[7]=_*S+v*E+y*A+b*M,i[11]=_*C+v*D+y*ee+b*ne,i[15]=_*w+v*O+y*te+b*re,this}multiplyScalar(e){let t=this.elements;return t[0]*=e,t[4]*=e,t[8]*=e,t[12]*=e,t[1]*=e,t[5]*=e,t[9]*=e,t[13]*=e,t[2]*=e,t[6]*=e,t[10]*=e,t[14]*=e,t[3]*=e,t[7]*=e,t[11]*=e,t[15]*=e,this}determinant(){let e=this.elements,t=e[0],n=e[4],r=e[8],i=e[12],a=e[1],o=e[5],s=e[9],c=e[13],l=e[2],u=e[6],d=e[10],f=e[14],p=e[3],m=e[7],h=e[11],g=e[15],_=s*f-c*d,v=o*f-c*u,y=o*d-s*u,b=a*f-c*l,x=a*d-s*l,S=a*u-o*l;return t*(m*_-h*v+g*y)-n*(p*_-h*b+g*x)+r*(p*v-m*b+g*S)-i*(p*y-m*x+h*S)}determinantAffine(){let e=this.elements,t=e[0],n=e[4],r=e[8],i=e[1],a=e[5],o=e[9],s=e[2],c=e[6],l=e[10];return t*(a*l-o*c)-n*(i*l-o*s)+r*(i*c-a*s)}transpose(){let e=this.elements,t;return t=e[1],e[1]=e[4],e[4]=t,t=e[2],e[2]=e[8],e[8]=t,t=e[6],e[6]=e[9],e[9]=t,t=e[3],e[3]=e[12],e[12]=t,t=e[7],e[7]=e[13],e[13]=t,t=e[11],e[11]=e[14],e[14]=t,this}setPosition(e,t,n){let r=this.elements;return e.isVector3?(r[12]=e.x,r[13]=e.y,r[14]=e.z):(r[12]=e,r[13]=t,r[14]=n),this}invert(){let e=this.elements,t=e[0],n=e[1],r=e[2],i=e[3],a=e[4],o=e[5],s=e[6],c=e[7],l=e[8],u=e[9],d=e[10],f=e[11],p=e[12],m=e[13],h=e[14],g=e[15],_=t*o-n*a,v=t*s-r*a,y=t*c-i*a,b=n*s-r*o,x=n*c-i*o,S=r*c-i*s,C=l*m-u*p,w=l*h-d*p,T=l*g-f*p,E=u*h-d*m,D=u*g-f*m,O=d*g-f*h,k=_*O-v*D+y*E+b*T-x*w+S*C;if(k===0)return this.set(0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0);let A=1/k;return e[0]=(o*O-s*D+c*E)*A,e[1]=(r*D-n*O-i*E)*A,e[2]=(m*S-h*x+g*b)*A,e[3]=(d*x-u*S-f*b)*A,e[4]=(s*T-a*O-c*w)*A,e[5]=(t*O-r*T+i*w)*A,e[6]=(h*y-p*S-g*v)*A,e[7]=(l*S-d*y+f*v)*A,e[8]=(a*D-o*T+c*C)*A,e[9]=(n*T-t*D-i*C)*A,e[10]=(p*x-m*y+g*_)*A,e[11]=(u*y-l*x-f*_)*A,e[12]=(o*w-a*E-s*C)*A,e[13]=(t*E-n*w+r*C)*A,e[14]=(m*v-p*b-h*_)*A,e[15]=(l*b-u*v+d*_)*A,this}scale(e){let t=this.elements,n=e.x,r=e.y,i=e.z;return t[0]*=n,t[4]*=r,t[8]*=i,t[1]*=n,t[5]*=r,t[9]*=i,t[2]*=n,t[6]*=r,t[10]*=i,t[3]*=n,t[7]*=r,t[11]*=i,this}getMaxScaleOnAxis(){let e=this.elements,t=e[0]*e[0]+e[1]*e[1]+e[2]*e[2],n=e[4]*e[4]+e[5]*e[5]+e[6]*e[6],r=e[8]*e[8]+e[9]*e[9]+e[10]*e[10];return Math.sqrt(Math.max(t,n,r))}makeTranslation(e,t,n){return e.isVector3?this.set(1,0,0,e.x,0,1,0,e.y,0,0,1,e.z,0,0,0,1):this.set(1,0,0,e,0,1,0,t,0,0,1,n,0,0,0,1),this}makeRotationX(e){let t=Math.cos(e),n=Math.sin(e);return this.set(1,0,0,0,0,t,-n,0,0,n,t,0,0,0,0,1),this}makeRotationY(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,0,n,0,0,1,0,0,-n,0,t,0,0,0,0,1),this}makeRotationZ(e){let t=Math.cos(e),n=Math.sin(e);return this.set(t,-n,0,0,n,t,0,0,0,0,1,0,0,0,0,1),this}makeRotationAxis(e,t){let n=Math.cos(t),r=Math.sin(t),i=1-n,a=e.x,o=e.y,s=e.z,c=i*a,l=i*o;return this.set(c*a+n,c*o-r*s,c*s+r*o,0,c*o+r*s,l*o+n,l*s-r*a,0,c*s-r*o,l*s+r*a,i*s*s+n,0,0,0,0,1),this}makeScale(e,t,n){return this.set(e,0,0,0,0,t,0,0,0,0,n,0,0,0,0,1),this}makeShear(e,t,n,r,i,a){return this.set(1,n,i,0,e,1,a,0,t,r,1,0,0,0,0,1),this}compose(e,t,n){let r=this.elements,i=t._x,a=t._y,o=t._z,s=t._w,c=i+i,l=a+a,u=o+o,d=i*c,f=i*l,p=i*u,m=a*l,h=a*u,g=o*u,_=s*c,v=s*l,y=s*u,b=n.x,x=n.y,S=n.z;return r[0]=(1-(m+g))*b,r[1]=(f+y)*b,r[2]=(p-v)*b,r[3]=0,r[4]=(f-y)*x,r[5]=(1-(d+g))*x,r[6]=(h+_)*x,r[7]=0,r[8]=(p+v)*S,r[9]=(h-_)*S,r[10]=(1-(d+m))*S,r[11]=0,r[12]=e.x,r[13]=e.y,r[14]=e.z,r[15]=1,this}decompose(e,t,n){let r=this.elements;e.x=r[12],e.y=r[13],e.z=r[14];let i=this.determinantAffine();if(i===0)return n.set(1,1,1),t.identity(),this;let a=Bt.set(r[0],r[1],r[2]).length(),o=Bt.set(r[4],r[5],r[6]).length(),s=Bt.set(r[8],r[9],r[10]).length();i<0&&(a=-a),Vt.copy(this);let c=1/a,l=1/o,u=1/s;return Vt.elements[0]*=c,Vt.elements[1]*=c,Vt.elements[2]*=c,Vt.elements[4]*=l,Vt.elements[5]*=l,Vt.elements[6]*=l,Vt.elements[8]*=u,Vt.elements[9]*=u,Vt.elements[10]*=u,t.setFromRotationMatrix(Vt),n.x=a,n.y=o,n.z=s,this}makePerspective(e,t,n,r,i,a,o=Xe,s=!1){let c=this.elements,l=2*i/(t-e),u=2*i/(n-r),d=(t+e)/(t-e),f=(n+r)/(n-r),p,m;if(s)p=i/(a-i),m=a*i/(a-i);else if(o===2e3)p=-(a+i)/(a-i),m=-2*a*i/(a-i);else if(o===2001)p=-a/(a-i),m=-a*i/(a-i);else throw Error(`THREE.Matrix4.makePerspective(): Invalid coordinate system: `+o);return c[0]=l,c[4]=0,c[8]=d,c[12]=0,c[1]=0,c[5]=u,c[9]=f,c[13]=0,c[2]=0,c[6]=0,c[10]=p,c[14]=m,c[3]=0,c[7]=0,c[11]=-1,c[15]=0,this}makeOrthographic(e,t,n,r,i,a,o=Xe,s=!1){let c=this.elements,l=2/(t-e),u=2/(n-r),d=-(t+e)/(t-e),f=-(n+r)/(n-r),p,m;if(s)p=1/(a-i),m=a/(a-i);else if(o===2e3)p=-2/(a-i),m=-(a+i)/(a-i);else if(o===2001)p=-1/(a-i),m=-i/(a-i);else throw Error(`THREE.Matrix4.makeOrthographic(): Invalid coordinate system: `+o);return c[0]=l,c[4]=0,c[8]=0,c[12]=d,c[1]=0,c[5]=u,c[9]=0,c[13]=f,c[2]=0,c[6]=0,c[10]=p,c[14]=m,c[3]=0,c[7]=0,c[11]=0,c[15]=1,this}equals(e){let t=this.elements,n=e.elements;for(let e=0;e<16;e++)if(t[e]!==n[e])return!1;return!0}fromArray(e,t=0){for(let n=0;n<16;n++)this.elements[n]=e[n+t];return this}toArray(e=[],t=0){let n=this.elements;return e[t]=n[0],e[t+1]=n[1],e[t+2]=n[2],e[t+3]=n[3],e[t+4]=n[4],e[t+5]=n[5],e[t+6]=n[6],e[t+7]=n[7],e[t+8]=n[8],e[t+9]=n[9],e[t+10]=n[10],e[t+11]=n[11],e[t+12]=n[12],e[t+13]=n[13],e[t+14]=n[14],e[t+15]=n[15],e}},Bt=new V,Vt=new U,Ht=new V(0,0,0),Ut=new V(1,1,1),Wt=new V,Gt=new V,Kt=new V,qt=new U,Jt=new _t,Yt=class e{constructor(t=0,n=0,r=0,i=e.DEFAULT_ORDER){this.isEuler=!0,this._x=t,this._y=n,this._z=r,this._order=i}get x(){return this._x}set x(e){this._x=e,this._onChangeCallback()}get y(){return this._y}set y(e){this._y=e,this._onChangeCallback()}get z(){return this._z}set z(e){this._z=e,this._onChangeCallback()}get order(){return this._order}set order(e){this._order=e,this._onChangeCallback()}set(e,t,n,r=this._order){return this._x=e,this._y=t,this._z=n,this._order=r,this._onChangeCallback(),this}clone(){return new this.constructor(this._x,this._y,this._z,this._order)}copy(e){return this._x=e._x,this._y=e._y,this._z=e._z,this._order=e._order,this._onChangeCallback(),this}setFromRotationMatrix(e,t=this._order,n=!0){let r=e.elements,i=r[0],a=r[4],o=r[8],s=r[1],c=r[5],l=r[9],u=r[2],d=r[6],f=r[10];switch(t){case`XYZ`:this._y=Math.asin(z(o,-1,1)),Math.abs(o)<.9999999?(this._x=Math.atan2(-l,f),this._z=Math.atan2(-a,i)):(this._x=Math.atan2(d,c),this._z=0);break;case`YXZ`:this._x=Math.asin(-z(l,-1,1)),Math.abs(l)<.9999999?(this._y=Math.atan2(o,f),this._z=Math.atan2(s,c)):(this._y=Math.atan2(-u,i),this._z=0);break;case`ZXY`:this._x=Math.asin(z(d,-1,1)),Math.abs(d)<.9999999?(this._y=Math.atan2(-u,f),this._z=Math.atan2(-a,c)):(this._y=0,this._z=Math.atan2(s,i));break;case`ZYX`:this._y=Math.asin(-z(u,-1,1)),Math.abs(u)<.9999999?(this._x=Math.atan2(d,f),this._z=Math.atan2(s,i)):(this._x=0,this._z=Math.atan2(-a,c));break;case`YZX`:this._z=Math.asin(z(s,-1,1)),Math.abs(s)<.9999999?(this._x=Math.atan2(-l,c),this._y=Math.atan2(-u,i)):(this._x=0,this._y=Math.atan2(o,f));break;case`XZY`:this._z=Math.asin(-z(a,-1,1)),Math.abs(a)<.9999999?(this._x=Math.atan2(d,c),this._y=Math.atan2(o,i)):(this._x=Math.atan2(-l,f),this._y=0);break;default:L(`Euler: .setFromRotationMatrix() encountered an unknown order: `+t)}return this._order=t,n===!0&&this._onChangeCallback(),this}setFromQuaternion(e,t,n){return qt.makeRotationFromQuaternion(e),this.setFromRotationMatrix(qt,t,n)}setFromVector3(e,t=this._order){return this.set(e.x,e.y,e.z,t)}reorder(e){return Jt.setFromEuler(this),this.setFromQuaternion(Jt,e)}equals(e){return e._x===this._x&&e._y===this._y&&e._z===this._z&&e._order===this._order}fromArray(e){return this._x=e[0],this._y=e[1],this._z=e[2],e[3]!==void 0&&(this._order=e[3]),this._onChangeCallback(),this}toArray(e=[],t=0){return e[t]=this._x,e[t+1]=this._y,e[t+2]=this._z,e[t+3]=this._order,e}_onChange(e){return this._onChangeCallback=e,this}_onChangeCallback(){}*[Symbol.iterator](){yield this._x,yield this._y,yield this._z,yield this._order}};Yt.DEFAULT_ORDER=`XYZ`;var Xt=class{constructor(){this.mask=1}set(e){this.mask=(1<<e|0)>>>0}enable(e){this.mask|=1<<e|0}enableAll(){this.mask=-1}toggle(e){this.mask^=1<<e|0}disable(e){this.mask&=~(1<<e|0)}disableAll(){this.mask=0}test(e){return(this.mask&e.mask)!==0}isEnabled(e){return(this.mask&(1<<e|0))!=0}},Zt=0,Qt=new V,$t=new _t,en=new U,tn=new V,nn=new V,rn=new V,an=new _t,on=new V(1,0,0),sn=new V(0,1,0),cn=new V(0,0,1),ln={type:`added`},un={type:`removed`},dn={type:`childadded`,child:null},fn={type:`childremoved`,child:null},pn=class e extends ct{constructor(){super(),this.isObject3D=!0,Object.defineProperty(this,"id",{value:Zt++}),this.uuid=ft(),this.name=``,this.type=`Object3D`,this.parent=null,this.children=[],this.up=e.DEFAULT_UP.clone();let t=new V,n=new Yt,r=new _t,i=new V(1,1,1);function a(){r.setFromEuler(n,!1)}function o(){n.setFromQuaternion(r,void 0,!1)}n._onChange(a),r._onChange(o),Object.defineProperties(this,{position:{configurable:!0,enumerable:!0,value:t},rotation:{configurable:!0,enumerable:!0,value:n},quaternion:{configurable:!0,enumerable:!0,value:r},scale:{configurable:!0,enumerable:!0,value:i},modelViewMatrix:{value:new U},normalMatrix:{value:new H}}),this.matrix=new U,this.matrixWorld=new U,this.matrixAutoUpdate=e.DEFAULT_MATRIX_AUTO_UPDATE,this.matrixWorldAutoUpdate=e.DEFAULT_MATRIX_WORLD_AUTO_UPDATE,this.matrixWorldNeedsUpdate=!1,this.layers=new Xt,this.visible=!0,this.castShadow=!1,this.receiveShadow=!1,this.frustumCulled=!0,this.renderOrder=0,this.animations=[],this.customDepthMaterial=void 0,this.customDistanceMaterial=void 0,this.static=!1,this.userData={},this.pivot=null}onBeforeShadow(){}onAfterShadow(){}onBeforeRender(){}onAfterRender(){}applyMatrix4(e){this.matrixAutoUpdate&&this.updateMatrix(),this.matrix.premultiply(e),this.matrix.decompose(this.position,this.quaternion,this.scale)}applyQuaternion(e){return this.quaternion.premultiply(e),this}setRotationFromAxisAngle(e,t){this.quaternion.setFromAxisAngle(e,t)}setRotationFromEuler(e){this.quaternion.setFromEuler(e,!0)}setRotationFromMatrix(e){this.quaternion.setFromRotationMatrix(e)}setRotationFromQuaternion(e){this.quaternion.copy(e)}rotateOnAxis(e,t){return $t.setFromAxisAngle(e,t),this.quaternion.multiply($t),this}rotateOnWorldAxis(e,t){return $t.setFromAxisAngle(e,t),this.quaternion.premultiply($t),this}rotateX(e){return this.rotateOnAxis(on,e)}rotateY(e){return this.rotateOnAxis(sn,e)}rotateZ(e){return this.rotateOnAxis(cn,e)}translateOnAxis(e,t){return Qt.copy(e).applyQuaternion(this.quaternion),this.position.add(Qt.multiplyScalar(t)),this}translateX(e){return this.translateOnAxis(on,e)}translateY(e){return this.translateOnAxis(sn,e)}translateZ(e){return this.translateOnAxis(cn,e)}localToWorld(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4(this.matrixWorld)}worldToLocal(e){return this.updateWorldMatrix(!0,!1),e.applyMatrix4(en.copy(this.matrixWorld).invert())}lookAt(e,t,n){e.isVector3?tn.copy(e):tn.set(e,t,n);let r=this.parent;this.updateWorldMatrix(!0,!1),nn.setFromMatrixPosition(this.matrixWorld),this.isCamera||this.isLight?en.lookAt(nn,tn,this.up):en.lookAt(tn,nn,this.up),this.quaternion.setFromRotationMatrix(en),r&&(en.extractRotation(r.matrixWorld),$t.setFromRotationMatrix(en),this.quaternion.premultiply($t.invert()))}add(e){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.add(arguments[e]);return this}return e===this?(R(`Object3D.add: object can't be added as a child of itself.`,e),this):(e&&e.isObject3D?(e.removeFromParent(),e.parent=this,this.children.push(e),e.dispatchEvent(ln),dn.child=e,this.dispatchEvent(dn),dn.child=null):R(`Object3D.add: object not an instance of THREE.Object3D.`,e),this)}remove(e){if(arguments.length>1){for(let e=0;e<arguments.length;e++)this.remove(arguments[e]);return this}let t=this.children.indexOf(e);return t!==-1&&(e.parent=null,this.children.splice(t,1),e.dispatchEvent(un),fn.child=e,this.dispatchEvent(fn),fn.child=null),this}removeFromParent(){let e=this.parent;return e!==null&&e.remove(this),this}clear(){return this.remove(...this.children)}attach(e){return this.updateWorldMatrix(!0,!1),en.copy(this.matrixWorld).invert(),e.parent!==null&&(e.parent.updateWorldMatrix(!0,!1),en.multiply(e.parent.matrixWorld)),e.applyMatrix4(en),e.removeFromParent(),e.parent=this,this.children.push(e),e.updateWorldMatrix(!1,!0),e.dispatchEvent(ln),dn.child=e,this.dispatchEvent(dn),dn.child=null,this}getObjectById(e){return this.getObjectByProperty(`id`,e)}getObjectByName(e){return this.getObjectByProperty(`name`,e)}getObjectByProperty(e,t){if(this[e]===t)return this;for(let n=0,r=this.children.length;n<r;n++){let r=this.children[n].getObjectByProperty(e,t);if(r!==void 0)return r}}getObjectsByProperty(e,t,n=[]){this[e]===t&&n.push(this);let r=this.children;for(let i=0,a=r.length;i<a;i++)r[i].getObjectsByProperty(e,t,n);return n}getWorldPosition(e){return this.updateWorldMatrix(!0,!1),e.setFromMatrixPosition(this.matrixWorld)}getWorldQuaternion(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(nn,e,rn),e}getWorldScale(e){return this.updateWorldMatrix(!0,!1),this.matrixWorld.decompose(nn,an,e),e}getWorldDirection(e){this.updateWorldMatrix(!0,!1);let t=this.matrixWorld.elements;return e.set(t[8],t[9],t[10]).normalize()}raycast(){}traverse(e){e(this);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].traverse(e)}traverseVisible(e){if(this.visible===!1)return;e(this);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].traverseVisible(e)}traverseAncestors(e){let t=this.parent;t!==null&&(e(t),t.traverseAncestors(e))}updateMatrix(){this.matrix.compose(this.position,this.quaternion,this.scale);let e=this.pivot;if(e!==null){let t=e.x,n=e.y,r=e.z,i=this.matrix.elements;i[12]+=t-i[0]*t-i[4]*n-i[8]*r,i[13]+=n-i[1]*t-i[5]*n-i[9]*r,i[14]+=r-i[2]*t-i[6]*n-i[10]*r}this.matrixWorldNeedsUpdate=!0}updateMatrixWorld(e){this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||e)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,e=!0);let t=this.children;for(let n=0,r=t.length;n<r;n++)t[n].updateMatrixWorld(e)}updateWorldMatrix(e,t,n=!1){let r=this.parent;if(e===!0&&r!==null&&r.updateWorldMatrix(!0,!1),this.matrixAutoUpdate&&this.updateMatrix(),(this.matrixWorldNeedsUpdate||n)&&(this.matrixWorldAutoUpdate===!0&&(this.parent===null?this.matrixWorld.copy(this.matrix):this.matrixWorld.multiplyMatrices(this.parent.matrixWorld,this.matrix)),this.matrixWorldNeedsUpdate=!1,n=!0),t===!0){let e=this.children;for(let t=0,r=e.length;t<r;t++)e[t].updateWorldMatrix(!1,!0,n)}}toJSON(e){let t=e===void 0||typeof e==`string`,n={};t&&(e={geometries:{},materials:{},textures:{},images:{},shapes:{},skeletons:{},animations:{},nodes:{}},n.metadata={version:4.7,type:`Object`,generator:`Object3D.toJSON`});let r={};r.uuid=this.uuid,r.type=this.type,this.name!==``&&(r.name=this.name),this.castShadow===!0&&(r.castShadow=!0),this.receiveShadow===!0&&(r.receiveShadow=!0),this.visible===!1&&(r.visible=!1),this.frustumCulled===!1&&(r.frustumCulled=!1),this.renderOrder!==0&&(r.renderOrder=this.renderOrder),this.static!==!1&&(r.static=this.static),Object.keys(this.userData).length>0&&(r.userData=this.userData),r.layers=this.layers.mask,r.matrix=this.matrix.toArray(),r.up=this.up.toArray(),this.pivot!==null&&(r.pivot=this.pivot.toArray()),this.matrixAutoUpdate===!1&&(r.matrixAutoUpdate=!1),this.morphTargetDictionary!==void 0&&(r.morphTargetDictionary=Object.assign({},this.morphTargetDictionary)),this.morphTargetInfluences!==void 0&&(r.morphTargetInfluences=this.morphTargetInfluences.slice()),this.isInstancedMesh&&(r.type=`InstancedMesh`,r.count=this.count,r.instanceMatrix=this.instanceMatrix.toJSON(),this.instanceColor!==null&&(r.instanceColor=this.instanceColor.toJSON())),this.isBatchedMesh&&(r.type=`BatchedMesh`,r.perObjectFrustumCulled=this.perObjectFrustumCulled,r.sortObjects=this.sortObjects,r.drawRanges=this._drawRanges,r.reservedRanges=this._reservedRanges,r.geometryInfo=this._geometryInfo.map(e=>({...e,boundingBox:e.boundingBox?e.boundingBox.toJSON():void 0,boundingSphere:e.boundingSphere?e.boundingSphere.toJSON():void 0})),r.instanceInfo=this._instanceInfo.map(e=>({...e})),r.availableInstanceIds=this._availableInstanceIds.slice(),r.availableGeometryIds=this._availableGeometryIds.slice(),r.nextIndexStart=this._nextIndexStart,r.nextVertexStart=this._nextVertexStart,r.geometryCount=this._geometryCount,r.maxInstanceCount=this._maxInstanceCount,r.maxVertexCount=this._maxVertexCount,r.maxIndexCount=this._maxIndexCount,r.geometryInitialized=this._geometryInitialized,r.matricesTexture=this._matricesTexture.toJSON(e),r.indirectTexture=this._indirectTexture.toJSON(e),this._colorsTexture!==null&&(r.colorsTexture=this._colorsTexture.toJSON(e)),this.boundingSphere!==null&&(r.boundingSphere=this.boundingSphere.toJSON()),this.boundingBox!==null&&(r.boundingBox=this.boundingBox.toJSON()));function i(t,n){return t[n.uuid]===void 0&&(t[n.uuid]=n.toJSON(e)),n.uuid}if(this.isScene)this.background&&(this.background.isColor?r.background=this.background.toJSON():this.background.isTexture&&(r.background=this.background.toJSON(e).uuid)),this.environment&&this.environment.isTexture&&this.environment.isRenderTargetTexture!==!0&&(r.environment=this.environment.toJSON(e).uuid);else if(this.isMesh||this.isLine||this.isPoints){r.geometry=i(e.geometries,this.geometry);let t=this.geometry.parameters;if(t!==void 0&&t.shapes!==void 0){let n=t.shapes;if(Array.isArray(n))for(let t=0,r=n.length;t<r;t++){let r=n[t];i(e.shapes,r)}else i(e.shapes,n)}}if(this.isSkinnedMesh&&(r.bindMode=this.bindMode,r.bindMatrix=this.bindMatrix.toArray(),this.skeleton!==void 0&&(i(e.skeletons,this.skeleton),r.skeleton=this.skeleton.uuid)),this.material!==void 0)if(Array.isArray(this.material)){let t=[];for(let n=0,r=this.material.length;n<r;n++)t.push(i(e.materials,this.material[n]));r.material=t}else r.material=i(e.materials,this.material);if(this.children.length>0){r.children=[];for(let t=0;t<this.children.length;t++)r.children.push(this.children[t].toJSON(e).object)}if(this.animations.length>0){r.animations=[];for(let t=0;t<this.animations.length;t++){let n=this.animations[t];r.animations.push(i(e.animations,n))}}if(t){let t=a(e.geometries),r=a(e.materials),i=a(e.textures),o=a(e.images),s=a(e.shapes),c=a(e.skeletons),l=a(e.animations),u=a(e.nodes);t.length>0&&(n.geometries=t),r.length>0&&(n.materials=r),i.length>0&&(n.textures=i),o.length>0&&(n.images=o),s.length>0&&(n.shapes=s),c.length>0&&(n.skeletons=c),l.length>0&&(n.animations=l),u.length>0&&(n.nodes=u)}return n.object=r,n;function a(e){let t=[];for(let n in e){let r=e[n];delete r.metadata,t.push(r)}return t}}clone(e){return new this.constructor().copy(this,e)}copy(e,t=!0){if(this.name=e.name,this.up.copy(e.up),this.position.copy(e.position),this.rotation.order=e.rotation.order,this.quaternion.copy(e.quaternion),this.scale.copy(e.scale),this.pivot=e.pivot===null?null:e.pivot.clone(),this.matrix.copy(e.matrix),this.matrixWorld.copy(e.matrixWorld),this.matrixAutoUpdate=e.matrixAutoUpdate,this.matrixWorldAutoUpdate=e.matrixWorldAutoUpdate,this.matrixWorldNeedsUpdate=e.matrixWorldNeedsUpdate,this.layers.mask=e.layers.mask,this.visible=e.visible,this.castShadow=e.castShadow,this.receiveShadow=e.receiveShadow,this.frustumCulled=e.frustumCulled,this.renderOrder=e.renderOrder,this.static=e.static,this.animations=e.animations.slice(),this.userData=JSON.parse(JSON.stringify(e.userData)),t===!0)for(let t=0;t<e.children.length;t++){let n=e.children[t];this.add(n.clone())}return this}};pn.DEFAULT_UP=new V(0,1,0),pn.DEFAULT_MATRIX_AUTO_UPDATE=!0,pn.DEFAULT_MATRIX_WORLD_AUTO_UPDATE=!0;var mn=class extends pn{constructor(){super(),this.isGroup=!0,this.type=`Group`}},hn={type:`move`},gn=class{constructor(){this._targetRay=null,this._grip=null,this._hand=null}getHandSpace(){return this._hand===null&&(this._hand=new mn,this._hand.matrixAutoUpdate=!1,this._hand.visible=!1,this._hand.joints={},this._hand.inputState={pinching:!1}),this._hand}getTargetRaySpace(){return this._targetRay===null&&(this._targetRay=new mn,this._targetRay.matrixAutoUpdate=!1,this._targetRay.visible=!1,this._targetRay.hasLinearVelocity=!1,this._targetRay.linearVelocity=new V,this._targetRay.hasAngularVelocity=!1,this._targetRay.angularVelocity=new V),this._targetRay}getGripSpace(){return this._grip===null&&(this._grip=new mn,this._grip.matrixAutoUpdate=!1,this._grip.visible=!1,this._grip.hasLinearVelocity=!1,this._grip.linearVelocity=new V,this._grip.hasAngularVelocity=!1,this._grip.angularVelocity=new V,this._grip.eventsEnabled=!1),this._grip}dispatchEvent(e){return this._targetRay!==null&&this._targetRay.dispatchEvent(e),this._grip!==null&&this._grip.dispatchEvent(e),this._hand!==null&&this._hand.dispatchEvent(e),this}connect(e){if(e&&e.hand){let t=this._hand;if(t)for(let n of e.hand.values())this._getHandJoint(t,n)}return this.dispatchEvent({type:`connected`,data:e}),this}disconnect(e){return this.dispatchEvent({type:`disconnected`,data:e}),this._targetRay!==null&&(this._targetRay.visible=!1),this._grip!==null&&(this._grip.visible=!1),this._hand!==null&&(this._hand.visible=!1),this}update(e,t,n){let r=null,i=null,a=null,o=this._targetRay,s=this._grip,c=this._hand;if(e&&t.session.visibilityState!==`visible-blurred`){if(c&&e.hand){a=!0;for(let r of e.hand.values()){let e=t.getJointPose(r,n),i=this._getHandJoint(c,r);e!==null&&(i.matrix.fromArray(e.transform.matrix),i.matrix.decompose(i.position,i.rotation,i.scale),i.matrixWorldNeedsUpdate=!0,i.jointRadius=e.radius),i.visible=e!==null}let r=c.joints[`index-finger-tip`],i=c.joints[`thumb-tip`],o=r.position.distanceTo(i.position);c.inputState.pinching&&o>.025?(c.inputState.pinching=!1,this.dispatchEvent({type:`pinchend`,handedness:e.handedness,target:this})):!c.inputState.pinching&&o<=.015&&(c.inputState.pinching=!0,this.dispatchEvent({type:`pinchstart`,handedness:e.handedness,target:this}))}else s!==null&&e.gripSpace&&(i=t.getPose(e.gripSpace,n),i!==null&&(s.matrix.fromArray(i.transform.matrix),s.matrix.decompose(s.position,s.rotation,s.scale),s.matrixWorldNeedsUpdate=!0,i.linearVelocity?(s.hasLinearVelocity=!0,s.linearVelocity.copy(i.linearVelocity)):s.hasLinearVelocity=!1,i.angularVelocity?(s.hasAngularVelocity=!0,s.angularVelocity.copy(i.angularVelocity)):s.hasAngularVelocity=!1,s.eventsEnabled&&s.dispatchEvent({type:`gripUpdated`,data:e,target:this})));o!==null&&(r=t.getPose(e.targetRaySpace,n),r===null&&i!==null&&(r=i),r!==null&&(o.matrix.fromArray(r.transform.matrix),o.matrix.decompose(o.position,o.rotation,o.scale),o.matrixWorldNeedsUpdate=!0,r.linearVelocity?(o.hasLinearVelocity=!0,o.linearVelocity.copy(r.linearVelocity)):o.hasLinearVelocity=!1,r.angularVelocity?(o.hasAngularVelocity=!0,o.angularVelocity.copy(r.angularVelocity)):o.hasAngularVelocity=!1,this.dispatchEvent(hn)))}return o!==null&&(o.visible=r!==null),s!==null&&(s.visible=i!==null),c!==null&&(c.visible=a!==null),this}_getHandJoint(e,t){if(e.joints[t.jointName]===void 0){let n=new mn;n.matrixAutoUpdate=!1,n.visible=!1,e.joints[t.jointName]=n,e.add(n)}return e.joints[t.jointName]}},_n={aliceblue:15792383,antiquewhite:16444375,aqua:65535,aquamarine:8388564,azure:15794175,beige:16119260,bisque:16770244,black:0,blanchedalmond:16772045,blue:255,blueviolet:9055202,brown:10824234,burlywood:14596231,cadetblue:6266528,chartreuse:8388352,chocolate:13789470,coral:16744272,cornflowerblue:6591981,cornsilk:16775388,crimson:14423100,cyan:65535,darkblue:139,darkcyan:35723,darkgoldenrod:12092939,darkgray:11119017,darkgreen:25600,darkgrey:11119017,darkkhaki:12433259,darkmagenta:9109643,darkolivegreen:5597999,darkorange:16747520,darkorchid:10040012,darkred:9109504,darksalmon:15308410,darkseagreen:9419919,darkslateblue:4734347,darkslategray:3100495,darkslategrey:3100495,darkturquoise:52945,darkviolet:9699539,deeppink:16716947,deepskyblue:49151,dimgray:6908265,dimgrey:6908265,dodgerblue:2003199,firebrick:11674146,floralwhite:16775920,forestgreen:2263842,fuchsia:16711935,gainsboro:14474460,ghostwhite:16316671,gold:16766720,goldenrod:14329120,gray:8421504,green:32768,greenyellow:11403055,grey:8421504,honeydew:15794160,hotpink:16738740,indianred:13458524,indigo:4915330,ivory:16777200,khaki:15787660,lavender:15132410,lavenderblush:16773365,lawngreen:8190976,lemonchiffon:16775885,lightblue:11393254,lightcoral:15761536,lightcyan:14745599,lightgoldenrodyellow:16448210,lightgray:13882323,lightgreen:9498256,lightgrey:13882323,lightpink:16758465,lightsalmon:16752762,lightseagreen:2142890,lightskyblue:8900346,lightslategray:7833753,lightslategrey:7833753,lightsteelblue:11584734,lightyellow:16777184,lime:65280,limegreen:3329330,linen:16445670,magenta:16711935,maroon:8388608,mediumaquamarine:6737322,mediumblue:205,mediumorchid:12211667,mediumpurple:9662683,mediumseagreen:3978097,mediumslateblue:8087790,mediumspringgreen:64154,mediumturquoise:4772300,mediumvioletred:13047173,midnightblue:1644912,mintcream:16121850,mistyrose:16770273,moccasin:16770229,navajowhite:16768685,navy:128,oldlace:16643558,olive:8421376,olivedrab:7048739,orange:16753920,orangered:16729344,orchid:14315734,palegoldenrod:15657130,palegreen:10025880,paleturquoise:11529966,palevioletred:14381203,papayawhip:16773077,peachpuff:16767673,peru:13468991,pink:16761035,plum:14524637,powderblue:11591910,purple:8388736,rebeccapurple:6697881,red:16711680,rosybrown:12357519,royalblue:4286945,saddlebrown:9127187,salmon:16416882,sandybrown:16032864,seagreen:3050327,seashell:16774638,sienna:10506797,silver:12632256,skyblue:8900331,slateblue:6970061,slategray:7372944,slategrey:7372944,snow:16775930,springgreen:65407,steelblue:4620980,tan:13808780,teal:32896,thistle:14204888,tomato:16737095,turquoise:4251856,violet:15631086,wheat:16113331,white:16777215,whitesmoke:16119285,yellow:16776960,yellowgreen:10145074},vn={h:0,s:0,l:0},yn={h:0,s:0,l:0};function bn(e,t,n){return n<0&&(n+=1),n>1&&--n,n<1/6?e+(t-e)*6*n:n<1/2?t:n<2/3?e+(t-e)*6*(2/3-n):e}var W=class{constructor(e,t,n){return this.isColor=!0,this.r=1,this.g=1,this.b=1,this.set(e,t,n)}set(e,t,n){if(t===void 0&&n===void 0){let t=e;t&&t.isColor?this.copy(t):typeof t==`number`?this.setHex(t):typeof t==`string`&&this.setStyle(t)}else this.setRGB(e,t,n);return this}setScalar(e){return this.r=e,this.g=e,this.b=e,this}setHex(e,t=We){return e=Math.floor(e),this.r=(e>>16&255)/255,this.g=(e>>8&255)/255,this.b=(e&255)/255,wt.colorSpaceToWorking(this,t),this}setRGB(e,t,n,r=wt.workingColorSpace){return this.r=e,this.g=t,this.b=n,wt.colorSpaceToWorking(this,r),this}setHSL(e,t,n,r=wt.workingColorSpace){if(e=pt(e,1),t=z(t,0,1),n=z(n,0,1),t===0)this.r=this.g=this.b=n;else{let r=n<=.5?n*(1+t):n+t-n*t,i=2*n-r;this.r=bn(i,r,e+1/3),this.g=bn(i,r,e),this.b=bn(i,r,e-1/3)}return wt.colorSpaceToWorking(this,r),this}setStyle(e,t=We){function n(t){t!==void 0&&parseFloat(t)<1&&L(`Color: Alpha component of `+e+` will be ignored.`)}let r;if(r=/^(\w+)\(([^\)]*)\)/.exec(e)){let i,a=r[1],o=r[2];switch(a){case`rgb`:case`rgba`:if(i=/^\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setRGB(Math.min(255,parseInt(i[1],10))/255,Math.min(255,parseInt(i[2],10))/255,Math.min(255,parseInt(i[3],10))/255,t);if(i=/^\s*(\d+)\%\s*,\s*(\d+)\%\s*,\s*(\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setRGB(Math.min(100,parseInt(i[1],10))/100,Math.min(100,parseInt(i[2],10))/100,Math.min(100,parseInt(i[3],10))/100,t);break;case`hsl`:case`hsla`:if(i=/^\s*(\d*\.?\d+)\s*,\s*(\d*\.?\d+)\%\s*,\s*(\d*\.?\d+)\%\s*(?:,\s*(\d*\.?\d+)\s*)?$/.exec(o))return n(i[4]),this.setHSL(parseFloat(i[1])/360,parseFloat(i[2])/100,parseFloat(i[3])/100,t);break;default:L(`Color: Unknown color model `+e)}}else if(r=/^\#([A-Fa-f\d]+)$/.exec(e)){let n=r[1],i=n.length;if(i===3)return this.setRGB(parseInt(n.charAt(0),16)/15,parseInt(n.charAt(1),16)/15,parseInt(n.charAt(2),16)/15,t);if(i===6)return this.setHex(parseInt(n,16),t);L(`Color: Invalid hex color `+e)}else if(e&&e.length>0)return this.setColorName(e,t);return this}setColorName(e,t=We){let n=_n[e.toLowerCase()];return n===void 0?L(`Color: Unknown color `+e):this.setHex(n,t),this}clone(){return new this.constructor(this.r,this.g,this.b)}copy(e){return this.r=e.r,this.g=e.g,this.b=e.b,this}copySRGBToLinear(e){return this.r=Tt(e.r),this.g=Tt(e.g),this.b=Tt(e.b),this}copyLinearToSRGB(e){return this.r=Et(e.r),this.g=Et(e.g),this.b=Et(e.b),this}convertSRGBToLinear(){return this.copySRGBToLinear(this),this}convertLinearToSRGB(){return this.copyLinearToSRGB(this),this}getHex(e=We){return wt.workingToColorSpace(xn.copy(this),e),Math.round(z(xn.r*255,0,255))*65536+Math.round(z(xn.g*255,0,255))*256+Math.round(z(xn.b*255,0,255))}getHexString(e=We){return(`000000`+this.getHex(e).toString(16)).slice(-6)}getHSL(e,t=wt.workingColorSpace){wt.workingToColorSpace(xn.copy(this),t);let n=xn.r,r=xn.g,i=xn.b,a=Math.max(n,r,i),o=Math.min(n,r,i),s,c,l=(o+a)/2;if(o===a)s=0,c=0;else{let e=a-o;switch(c=l<=.5?e/(a+o):e/(2-a-o),a){case n:s=(r-i)/e+(r<i?6:0);break;case r:s=(i-n)/e+2;break;case i:s=(n-r)/e+4;break}s/=6}return e.h=s,e.s=c,e.l=l,e}getRGB(e,t=wt.workingColorSpace){return wt.workingToColorSpace(xn.copy(this),t),e.r=xn.r,e.g=xn.g,e.b=xn.b,e}getStyle(e=We){wt.workingToColorSpace(xn.copy(this),e);let t=xn.r,n=xn.g,r=xn.b;return e===`srgb`?`rgb(${Math.round(t*255)},${Math.round(n*255)},${Math.round(r*255)})`:`color(${e} ${t.toFixed(3)} ${n.toFixed(3)} ${r.toFixed(3)})`}offsetHSL(e,t,n){return this.getHSL(vn),this.setHSL(vn.h+e,vn.s+t,vn.l+n)}add(e){return this.r+=e.r,this.g+=e.g,this.b+=e.b,this}addColors(e,t){return this.r=e.r+t.r,this.g=e.g+t.g,this.b=e.b+t.b,this}addScalar(e){return this.r+=e,this.g+=e,this.b+=e,this}sub(e){return this.r=Math.max(0,this.r-e.r),this.g=Math.max(0,this.g-e.g),this.b=Math.max(0,this.b-e.b),this}multiply(e){return this.r*=e.r,this.g*=e.g,this.b*=e.b,this}multiplyScalar(e){return this.r*=e,this.g*=e,this.b*=e,this}lerp(e,t){return this.r+=(e.r-this.r)*t,this.g+=(e.g-this.g)*t,this.b+=(e.b-this.b)*t,this}lerpColors(e,t,n){return this.r=e.r+(t.r-e.r)*n,this.g=e.g+(t.g-e.g)*n,this.b=e.b+(t.b-e.b)*n,this}lerpHSL(e,t){this.getHSL(vn),e.getHSL(yn);let n=mt(vn.h,yn.h,t),r=mt(vn.s,yn.s,t),i=mt(vn.l,yn.l,t);return this.setHSL(n,r,i),this}setFromVector3(e){return this.r=e.x,this.g=e.y,this.b=e.z,this}applyMatrix3(e){let t=this.r,n=this.g,r=this.b,i=e.elements;return this.r=i[0]*t+i[3]*n+i[6]*r,this.g=i[1]*t+i[4]*n+i[7]*r,this.b=i[2]*t+i[5]*n+i[8]*r,this}equals(e){return e.r===this.r&&e.g===this.g&&e.b===this.b}fromArray(e,t=0){return this.r=e[t],this.g=e[t+1],this.b=e[t+2],this}toArray(e=[],t=0){return e[t]=this.r,e[t+1]=this.g,e[t+2]=this.b,e}fromBufferAttribute(e,t){return this.r=e.getX(t),this.g=e.getY(t),this.b=e.getZ(t),this}toJSON(){return this.getHex()}*[Symbol.iterator](){yield this.r,yield this.g,yield this.b}},xn=new W;W.NAMES=_n;var Sn=class e{constructor(e,t=25e-5){this.isFogExp2=!0,this.name=``,this.color=new W(e),this.density=t}clone(){return new e(this.color,this.density)}toJSON(){return{type:`FogExp2`,name:this.name,color:this.color.getHex(),density:this.density}}},Cn=class e{constructor(e,t=1,n=1e3){this.isFog=!0,this.name=``,this.color=new W(e),this.near=t,this.far=n}clone(){return new e(this.color,this.near,this.far)}toJSON(){return{type:`Fog`,name:this.name,color:this.color.getHex(),near:this.near,far:this.far}}},wn=class extends pn{constructor(){super(),this.isScene=!0,this.type=`Scene`,this.background=null,this.environment=null,this.fog=null,this.backgroundBlurriness=0,this.backgroundIntensity=1,this.backgroundRotation=new Yt,this.environmentIntensity=1,this.environmentRotation=new Yt,this.overrideMaterial=null,typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}copy(e,t){return super.copy(e,t),e.background!==null&&(this.background=e.background.clone()),e.environment!==null&&(this.environment=e.environment.clone()),e.fog!==null&&(this.fog=e.fog.clone()),this.backgroundBlurriness=e.backgroundBlurriness,this.backgroundIntensity=e.backgroundIntensity,this.backgroundRotation.copy(e.backgroundRotation),this.environmentIntensity=e.environmentIntensity,this.environmentRotation.copy(e.environmentRotation),e.overrideMaterial!==null&&(this.overrideMaterial=e.overrideMaterial.clone()),this.matrixAutoUpdate=e.matrixAutoUpdate,this}toJSON(e){let t=super.toJSON(e);return this.fog!==null&&(t.object.fog=this.fog.toJSON()),this.backgroundBlurriness>0&&(t.object.backgroundBlurriness=this.backgroundBlurriness),this.backgroundIntensity!==1&&(t.object.backgroundIntensity=this.backgroundIntensity),t.object.backgroundRotation=this.backgroundRotation.toArray(),this.environmentIntensity!==1&&(t.object.environmentIntensity=this.environmentIntensity),t.object.environmentRotation=this.environmentRotation.toArray(),t}},Tn=new V,En=new V,Dn=new V,On=new V,kn=new V,An=new V,jn=new V,Mn=new V,Nn=new V,Pn=new V,Fn=new Ft,In=new Ft,Ln=new Ft,Rn=class e{constructor(e=new V,t=new V,n=new V){this.a=e,this.b=t,this.c=n}static getNormal(e,t,n,r){r.subVectors(n,t),Tn.subVectors(e,t),r.cross(Tn);let i=r.lengthSq();return i>0?r.multiplyScalar(1/Math.sqrt(i)):r.set(0,0,0)}static getBarycoord(e,t,n,r,i){Tn.subVectors(r,t),En.subVectors(n,t),Dn.subVectors(e,t);let a=Tn.dot(Tn),o=Tn.dot(En),s=Tn.dot(Dn),c=En.dot(En),l=En.dot(Dn),u=a*c-o*o;if(u===0)return i.set(0,0,0),null;let d=1/u,f=(c*s-o*l)*d,p=(a*l-o*s)*d;return i.set(1-f-p,p,f)}static containsPoint(e,t,n,r){return this.getBarycoord(e,t,n,r,On)===null?!1:On.x>=0&&On.y>=0&&On.x+On.y<=1}static getInterpolation(e,t,n,r,i,a,o,s){return this.getBarycoord(e,t,n,r,On)===null?(s.x=0,s.y=0,`z`in s&&(s.z=0),`w`in s&&(s.w=0),null):(s.setScalar(0),s.addScaledVector(i,On.x),s.addScaledVector(a,On.y),s.addScaledVector(o,On.z),s)}static getInterpolatedAttribute(e,t,n,r,i,a){return Fn.setScalar(0),In.setScalar(0),Ln.setScalar(0),Fn.fromBufferAttribute(e,t),In.fromBufferAttribute(e,n),Ln.fromBufferAttribute(e,r),a.setScalar(0),a.addScaledVector(Fn,i.x),a.addScaledVector(In,i.y),a.addScaledVector(Ln,i.z),a}static isFrontFacing(e,t,n,r){return Tn.subVectors(n,t),En.subVectors(e,t),Tn.cross(En).dot(r)<0}set(e,t,n){return this.a.copy(e),this.b.copy(t),this.c.copy(n),this}setFromPointsAndIndices(e,t,n,r){return this.a.copy(e[t]),this.b.copy(e[n]),this.c.copy(e[r]),this}setFromAttributeAndIndices(e,t,n,r){return this.a.fromBufferAttribute(e,t),this.b.fromBufferAttribute(e,n),this.c.fromBufferAttribute(e,r),this}clone(){return new this.constructor().copy(this)}copy(e){return this.a.copy(e.a),this.b.copy(e.b),this.c.copy(e.c),this}getArea(){return Tn.subVectors(this.c,this.b),En.subVectors(this.a,this.b),Tn.cross(En).length()*.5}getMidpoint(e){return e.addVectors(this.a,this.b).add(this.c).multiplyScalar(1/3)}getNormal(t){return e.getNormal(this.a,this.b,this.c,t)}getPlane(e){return e.setFromCoplanarPoints(this.a,this.b,this.c)}getBarycoord(t,n){return e.getBarycoord(t,this.a,this.b,this.c,n)}getInterpolation(t,n,r,i,a){return e.getInterpolation(t,this.a,this.b,this.c,n,r,i,a)}containsPoint(t){return e.containsPoint(t,this.a,this.b,this.c)}isFrontFacing(t){return e.isFrontFacing(this.a,this.b,this.c,t)}intersectsBox(e){return e.intersectsTriangle(this)}closestPointToPoint(e,t){let n=this.a,r=this.b,i=this.c,a,o;kn.subVectors(r,n),An.subVectors(i,n),Mn.subVectors(e,n);let s=kn.dot(Mn),c=An.dot(Mn);if(s<=0&&c<=0)return t.copy(n);Nn.subVectors(e,r);let l=kn.dot(Nn),u=An.dot(Nn);if(l>=0&&u<=l)return t.copy(r);let d=s*u-l*c;if(d<=0&&s>=0&&l<=0)return a=s/(s-l),t.copy(n).addScaledVector(kn,a);Pn.subVectors(e,i);let f=kn.dot(Pn),p=An.dot(Pn);if(p>=0&&f<=p)return t.copy(i);let m=f*c-s*p;if(m<=0&&c>=0&&p<=0)return o=c/(c-p),t.copy(n).addScaledVector(An,o);let h=l*p-f*u;if(h<=0&&u-l>=0&&f-p>=0)return jn.subVectors(i,r),o=(u-l)/(u-l+(f-p)),t.copy(r).addScaledVector(jn,o);let g=1/(h+m+d);return a=m*g,o=d*g,t.copy(n).addScaledVector(kn,a).addScaledVector(An,o)}equals(e){return e.a.equals(this.a)&&e.b.equals(this.b)&&e.c.equals(this.c)}},zn=class{constructor(e=new V(1/0,1/0,1/0),t=new V(-1/0,-1/0,-1/0)){this.isBox3=!0,this.min=e,this.max=t}set(e,t){return this.min.copy(e),this.max.copy(t),this}setFromArray(e){this.makeEmpty();for(let t=0,n=e.length;t<n;t+=3)this.expandByPoint(Vn.fromArray(e,t));return this}setFromBufferAttribute(e){this.makeEmpty();for(let t=0,n=e.count;t<n;t++)this.expandByPoint(Vn.fromBufferAttribute(e,t));return this}setFromPoints(e){this.makeEmpty();for(let t=0,n=e.length;t<n;t++)this.expandByPoint(e[t]);return this}setFromCenterAndSize(e,t){let n=Vn.copy(t).multiplyScalar(.5);return this.min.copy(e).sub(n),this.max.copy(e).add(n),this}setFromObject(e,t=!1){return this.makeEmpty(),this.expandByObject(e,t)}clone(){return new this.constructor().copy(this)}copy(e){return this.min.copy(e.min),this.max.copy(e.max),this}makeEmpty(){return this.min.x=this.min.y=this.min.z=1/0,this.max.x=this.max.y=this.max.z=-1/0,this}isEmpty(){return this.max.x<this.min.x||this.max.y<this.min.y||this.max.z<this.min.z}getCenter(e){return this.isEmpty()?e.set(0,0,0):e.addVectors(this.min,this.max).multiplyScalar(.5)}getSize(e){return this.isEmpty()?e.set(0,0,0):e.subVectors(this.max,this.min)}expandByPoint(e){return this.min.min(e),this.max.max(e),this}expandByVector(e){return this.min.sub(e),this.max.add(e),this}expandByScalar(e){return this.min.addScalar(-e),this.max.addScalar(e),this}expandByObject(e,t=!1){e.updateWorldMatrix(!1,!1);let n=e.geometry;if(n!==void 0){let r=n.getAttribute(`position`);if(t===!0&&r!==void 0&&e.isInstancedMesh!==!0)for(let t=0,n=r.count;t<n;t++)e.isMesh===!0?e.getVertexPosition(t,Vn):Vn.fromBufferAttribute(r,t),Vn.applyMatrix4(e.matrixWorld),this.expandByPoint(Vn);else e.boundingBox===void 0?(n.boundingBox===null&&n.computeBoundingBox(),Hn.copy(n.boundingBox)):(e.boundingBox===null&&e.computeBoundingBox(),Hn.copy(e.boundingBox)),Hn.applyMatrix4(e.matrixWorld),this.union(Hn)}let r=e.children;for(let e=0,n=r.length;e<n;e++)this.expandByObject(r[e],t);return this}containsPoint(e){return e.x>=this.min.x&&e.x<=this.max.x&&e.y>=this.min.y&&e.y<=this.max.y&&e.z>=this.min.z&&e.z<=this.max.z}containsBox(e){return this.min.x<=e.min.x&&e.max.x<=this.max.x&&this.min.y<=e.min.y&&e.max.y<=this.max.y&&this.min.z<=e.min.z&&e.max.z<=this.max.z}getParameter(e,t){return t.set((e.x-this.min.x)/(this.max.x-this.min.x),(e.y-this.min.y)/(this.max.y-this.min.y),(e.z-this.min.z)/(this.max.z-this.min.z))}intersectsBox(e){return e.max.x>=this.min.x&&e.min.x<=this.max.x&&e.max.y>=this.min.y&&e.min.y<=this.max.y&&e.max.z>=this.min.z&&e.min.z<=this.max.z}intersectsSphere(e){return this.clampPoint(e.center,Vn),Vn.distanceToSquared(e.center)<=e.radius*e.radius}intersectsPlane(e){let t,n;return e.normal.x>0?(t=e.normal.x*this.min.x,n=e.normal.x*this.max.x):(t=e.normal.x*this.max.x,n=e.normal.x*this.min.x),e.normal.y>0?(t+=e.normal.y*this.min.y,n+=e.normal.y*this.max.y):(t+=e.normal.y*this.max.y,n+=e.normal.y*this.min.y),e.normal.z>0?(t+=e.normal.z*this.min.z,n+=e.normal.z*this.max.z):(t+=e.normal.z*this.max.z,n+=e.normal.z*this.min.z),t<=-e.constant&&n>=-e.constant}intersectsTriangle(e){if(this.isEmpty())return!1;this.getCenter(Yn),Xn.subVectors(this.max,Yn),Un.subVectors(e.a,Yn),Wn.subVectors(e.b,Yn),Gn.subVectors(e.c,Yn),Kn.subVectors(Wn,Un),qn.subVectors(Gn,Wn),Jn.subVectors(Un,Gn);let t=[0,-Kn.z,Kn.y,0,-qn.z,qn.y,0,-Jn.z,Jn.y,Kn.z,0,-Kn.x,qn.z,0,-qn.x,Jn.z,0,-Jn.x,-Kn.y,Kn.x,0,-qn.y,qn.x,0,-Jn.y,Jn.x,0];return!$n(t,Un,Wn,Gn,Xn)||(t=[1,0,0,0,1,0,0,0,1],!$n(t,Un,Wn,Gn,Xn))?!1:(Zn.crossVectors(Kn,qn),t=[Zn.x,Zn.y,Zn.z],$n(t,Un,Wn,Gn,Xn))}clampPoint(e,t){return t.copy(e).clamp(this.min,this.max)}distanceToPoint(e){return this.clampPoint(e,Vn).distanceTo(e)}getBoundingSphere(e){return this.isEmpty()?e.makeEmpty():(this.getCenter(e.center),e.radius=this.getSize(Vn).length()*.5),e}intersect(e){return this.min.max(e.min),this.max.min(e.max),this.isEmpty()&&this.makeEmpty(),this}union(e){return this.min.min(e.min),this.max.max(e.max),this}applyMatrix4(e){return this.isEmpty()?this:(Bn[0].set(this.min.x,this.min.y,this.min.z).applyMatrix4(e),Bn[1].set(this.min.x,this.min.y,this.max.z).applyMatrix4(e),Bn[2].set(this.min.x,this.max.y,this.min.z).applyMatrix4(e),Bn[3].set(this.min.x,this.max.y,this.max.z).applyMatrix4(e),Bn[4].set(this.max.x,this.min.y,this.min.z).applyMatrix4(e),Bn[5].set(this.max.x,this.min.y,this.max.z).applyMatrix4(e),Bn[6].set(this.max.x,this.max.y,this.min.z).applyMatrix4(e),Bn[7].set(this.max.x,this.max.y,this.max.z).applyMatrix4(e),this.setFromPoints(Bn),this)}translate(e){return this.min.add(e),this.max.add(e),this}equals(e){return e.min.equals(this.min)&&e.max.equals(this.max)}toJSON(){return{min:this.min.toArray(),max:this.max.toArray()}}fromJSON(e){return this.min.fromArray(e.min),this.max.fromArray(e.max),this}},Bn=[new V,new V,new V,new V,new V,new V,new V,new V],Vn=new V,Hn=new zn,Un=new V,Wn=new V,Gn=new V,Kn=new V,qn=new V,Jn=new V,Yn=new V,Xn=new V,Zn=new V,Qn=new V;function $n(e,t,n,r,i){for(let a=0,o=e.length-3;a<=o;a+=3){Qn.fromArray(e,a);let o=i.x*Math.abs(Qn.x)+i.y*Math.abs(Qn.y)+i.z*Math.abs(Qn.z),s=t.dot(Qn),c=n.dot(Qn),l=r.dot(Qn);if(Math.max(-Math.max(s,c,l),Math.min(s,c,l))>o)return!1}return!0}var er=tr();function tr(){let e=new ArrayBuffer(4),t=new Float32Array(e),n=new Uint32Array(e),r=new Uint32Array(512),i=new Uint32Array(512);for(let e=0;e<256;++e){let t=e-127;t<-27?(r[e]=0,r[e|256]=32768,i[e]=24,i[e|256]=24):t<-14?(r[e]=1024>>-t-14,r[e|256]=1024>>-t-14|32768,i[e]=-t-1,i[e|256]=-t-1):t<=15?(r[e]=t+15<<10,r[e|256]=t+15<<10|32768,i[e]=13,i[e|256]=13):t<128?(r[e]=31744,r[e|256]=64512,i[e]=24,i[e|256]=24):(r[e]=31744,r[e|256]=64512,i[e]=13,i[e|256]=13)}let a=new Uint32Array(2048),o=new Uint32Array(64),s=new Uint32Array(64);for(let e=1;e<1024;++e){let t=e<<13,n=0;for(;!(t&8388608);)t<<=1,n-=8388608;t&=-8388609,n+=947912704,a[e]=t|n}for(let e=1024;e<2048;++e)a[e]=939524096+(e-1024<<13);for(let e=1;e<31;++e)o[e]=e<<23;o[31]=1199570944,o[32]=2147483648;for(let e=33;e<63;++e)o[e]=2147483648+(e-32<<23);o[63]=3347054592;for(let e=1;e<64;++e)e!==32&&(s[e]=1024);return{floatView:t,uint32View:n,baseTable:r,shiftTable:i,mantissaTable:a,exponentTable:o,offsetTable:s}}function nr(e){Math.abs(e)>65504&&L(`DataUtils.toHalfFloat(): Value out of range.`),e=z(e,-65504,65504),er.floatView[0]=e;let t=er.uint32View[0],n=t>>23&511;return er.baseTable[n]+((t&8388607)>>er.shiftTable[n])}function rr(e){let t=e>>10;return er.uint32View[0]=er.mantissaTable[er.offsetTable[t]+(e&1023)]+er.exponentTable[t],er.floatView[0]}var ir=class{static toHalfFloat(e){return nr(e)}static fromHalfFloat(e){return rr(e)}},ar=new V,or=new B,sr=0,cr=class extends ct{constructor(e,t,n=!1){if(super(),Array.isArray(e))throw TypeError(`THREE.BufferAttribute: array should be a Typed Array.`);this.isBufferAttribute=!0,Object.defineProperty(this,"id",{value:sr++}),this.name=``,this.array=e,this.itemSize=t,this.count=e===void 0?0:e.length/t,this.normalized=n,this.usage=Ye,this.updateRanges=[],this.gpuType=b,this.version=0}onUploadCallback(){}set needsUpdate(e){e===!0&&this.version++}setUsage(e){return this.usage=e,this}addUpdateRange(e,t){this.updateRanges.push({start:e,count:t})}clearUpdateRanges(){this.updateRanges.length=0}copy(e){return this.name=e.name,this.array=new e.array.constructor(e.array),this.itemSize=e.itemSize,this.count=e.count,this.normalized=e.normalized,this.usage=e.usage,this.gpuType=e.gpuType,this}copyAt(e,t,n){e*=this.itemSize,n*=t.itemSize;for(let r=0,i=this.itemSize;r<i;r++)this.array[e+r]=t.array[n+r];return this}copyArray(e){return this.array.set(e),this}applyMatrix3(e){if(this.itemSize===2)for(let t=0,n=this.count;t<n;t++)or.fromBufferAttribute(this,t),or.applyMatrix3(e),this.setXY(t,or.x,or.y);else if(this.itemSize===3)for(let t=0,n=this.count;t<n;t++)ar.fromBufferAttribute(this,t),ar.applyMatrix3(e),this.setXYZ(t,ar.x,ar.y,ar.z);return this}applyMatrix4(e){for(let t=0,n=this.count;t<n;t++)ar.fromBufferAttribute(this,t),ar.applyMatrix4(e),this.setXYZ(t,ar.x,ar.y,ar.z);return this}applyNormalMatrix(e){for(let t=0,n=this.count;t<n;t++)ar.fromBufferAttribute(this,t),ar.applyNormalMatrix(e),this.setXYZ(t,ar.x,ar.y,ar.z);return this}transformDirection(e){for(let t=0,n=this.count;t<n;t++)ar.fromBufferAttribute(this,t),ar.transformDirection(e),this.setXYZ(t,ar.x,ar.y,ar.z);return this}set(e,t=0){return this.array.set(e,t),this}getComponent(e,t){let n=this.array[e*this.itemSize+t];return this.normalized&&(n=ht(n,this.array)),n}setComponent(e,t,n){return this.normalized&&(n=gt(n,this.array)),this.array[e*this.itemSize+t]=n,this}getX(e){let t=this.array[e*this.itemSize];return this.normalized&&(t=ht(t,this.array)),t}setX(e,t){return this.normalized&&(t=gt(t,this.array)),this.array[e*this.itemSize]=t,this}getY(e){let t=this.array[e*this.itemSize+1];return this.normalized&&(t=ht(t,this.array)),t}setY(e,t){return this.normalized&&(t=gt(t,this.array)),this.array[e*this.itemSize+1]=t,this}getZ(e){let t=this.array[e*this.itemSize+2];return this.normalized&&(t=ht(t,this.array)),t}setZ(e,t){return this.normalized&&(t=gt(t,this.array)),this.array[e*this.itemSize+2]=t,this}getW(e){let t=this.array[e*this.itemSize+3];return this.normalized&&(t=ht(t,this.array)),t}setW(e,t){return this.normalized&&(t=gt(t,this.array)),this.array[e*this.itemSize+3]=t,this}setXY(e,t,n){return e*=this.itemSize,this.normalized&&(t=gt(t,this.array),n=gt(n,this.array)),this.array[e+0]=t,this.array[e+1]=n,this}setXYZ(e,t,n,r){return e*=this.itemSize,this.normalized&&(t=gt(t,this.array),n=gt(n,this.array),r=gt(r,this.array)),this.array[e+0]=t,this.array[e+1]=n,this.array[e+2]=r,this}setXYZW(e,t,n,r,i){return e*=this.itemSize,this.normalized&&(t=gt(t,this.array),n=gt(n,this.array),r=gt(r,this.array),i=gt(i,this.array)),this.array[e+0]=t,this.array[e+1]=n,this.array[e+2]=r,this.array[e+3]=i,this}onUpload(e){return this.onUploadCallback=e,this}clone(){return new this.constructor(this.array,this.itemSize).copy(this)}toJSON(){let e={itemSize:this.itemSize,type:this.array.constructor.name,array:Array.from(this.array),normalized:this.normalized};return this.name!==``&&(e.name=this.name),this.usage!==35044&&(e.usage=this.usage),e}dispose(){this.dispatchEvent({type:`dispose`})}},lr=class extends cr{constructor(e,t,n){super(new Uint16Array(e),t,n)}},ur=class extends cr{constructor(e,t,n){super(new Uint32Array(e),t,n)}},dr=class extends cr{constructor(e,t,n){super(new Float32Array(e),t,n)}},fr=new zn,pr=new V,mr=new V,hr=class{constructor(e=new V,t=-1){this.isSphere=!0,this.center=e,this.radius=t}set(e,t){return this.center.copy(e),this.radius=t,this}setFromPoints(e,t){let n=this.center;t===void 0?fr.setFromPoints(e).getCenter(n):n.copy(t);let r=0;for(let t=0,i=e.length;t<i;t++)r=Math.max(r,n.distanceToSquared(e[t]));return this.radius=Math.sqrt(r),this}copy(e){return this.center.copy(e.center),this.radius=e.radius,this}isEmpty(){return this.radius<0}makeEmpty(){return this.center.set(0,0,0),this.radius=-1,this}containsPoint(e){return e.distanceToSquared(this.center)<=this.radius*this.radius}distanceToPoint(e){return e.distanceTo(this.center)-this.radius}intersectsSphere(e){let t=this.radius+e.radius;return e.center.distanceToSquared(this.center)<=t*t}intersectsBox(e){return e.intersectsSphere(this)}intersectsPlane(e){return Math.abs(e.distanceToPoint(this.center))<=this.radius}clampPoint(e,t){let n=this.center.distanceToSquared(e);return t.copy(e),n>this.radius*this.radius&&(t.sub(this.center).normalize(),t.multiplyScalar(this.radius).add(this.center)),t}getBoundingBox(e){return this.isEmpty()?(e.makeEmpty(),e):(e.set(this.center,this.center),e.expandByScalar(this.radius),e)}applyMatrix4(e){return this.center.applyMatrix4(e),this.radius*=e.getMaxScaleOnAxis(),this}translate(e){return this.center.add(e),this}expandByPoint(e){if(this.isEmpty())return this.center.copy(e),this.radius=0,this;pr.subVectors(e,this.center);let t=pr.lengthSq();if(t>this.radius*this.radius){let e=Math.sqrt(t),n=(e-this.radius)*.5;this.center.addScaledVector(pr,n/e),this.radius+=n}return this}union(e){return e.isEmpty()?this:this.isEmpty()?(this.copy(e),this):(this.center.equals(e.center)===!0?this.radius=Math.max(this.radius,e.radius):(mr.subVectors(e.center,this.center).setLength(e.radius),this.expandByPoint(pr.copy(e.center).add(mr)),this.expandByPoint(pr.copy(e.center).sub(mr))),this)}equals(e){return e.center.equals(this.center)&&e.radius===this.radius}clone(){return new this.constructor().copy(this)}toJSON(){return{radius:this.radius,center:this.center.toArray()}}fromJSON(e){return this.radius=e.radius,this.center.fromArray(e.center),this}},gr=0,_r=new U,vr=new pn,yr=new V,br=new zn,xr=new zn,Sr=new V,Cr=class e extends ct{constructor(){super(),this.isBufferGeometry=!0,Object.defineProperty(this,"id",{value:gr++}),this.uuid=ft(),this.name=``,this.type=`BufferGeometry`,this.index=null,this.indirect=null,this.indirectOffset=0,this.attributes={},this.morphAttributes={},this.morphTargetsRelative=!1,this.groups=[],this.boundingBox=null,this.boundingSphere=null,this.drawRange={start:0,count:1/0},this.userData={},this._transformed=!1}getIndex(){return this.index}setIndex(e){return Array.isArray(e)?this.index=new(Ze(e)?ur:lr)(e,1):this.index=e,this}setIndirect(e,t=0){return this.indirect=e,this.indirectOffset=t,this}getIndirect(){return this.indirect}getAttribute(e){return this.attributes[e]}setAttribute(e,t){return this.attributes[e]=t,this}deleteAttribute(e){return delete this.attributes[e],this}hasAttribute(e){return this.attributes[e]!==void 0}addGroup(e,t,n=0){this.groups.push({start:e,count:t,materialIndex:n})}clearGroups(){this.groups=[]}setDrawRange(e,t){this.drawRange.start=e,this.drawRange.count=t}applyMatrix4(e){let t=this.attributes.position;t!==void 0&&(t.applyMatrix4(e),t.needsUpdate=!0);let n=this.attributes.normal;if(n!==void 0){let t=new H().getNormalMatrix(e);n.applyNormalMatrix(t),n.needsUpdate=!0}let r=this.attributes.tangent;return r!==void 0&&(r.transformDirection(e),r.needsUpdate=!0),this.boundingBox!==null&&this.computeBoundingBox(),this.boundingSphere!==null&&this.computeBoundingSphere(),this._transformed=!0,this}applyQuaternion(e){return _r.makeRotationFromQuaternion(e),this.applyMatrix4(_r),this}rotateX(e){return _r.makeRotationX(e),this.applyMatrix4(_r),this}rotateY(e){return _r.makeRotationY(e),this.applyMatrix4(_r),this}rotateZ(e){return _r.makeRotationZ(e),this.applyMatrix4(_r),this}translate(e,t,n){return _r.makeTranslation(e,t,n),this.applyMatrix4(_r),this}scale(e,t,n){return _r.makeScale(e,t,n),this.applyMatrix4(_r),this}lookAt(e){return vr.lookAt(e),vr.updateMatrix(),this.applyMatrix4(vr.matrix),this}center(){return this.computeBoundingBox(),this.boundingBox.getCenter(yr).negate(),this.translate(yr.x,yr.y,yr.z),this}setFromPoints(e){let t=this.getAttribute(`position`);if(t===void 0){let t=[];for(let n=0,r=e.length;n<r;n++){let r=e[n];t.push(r.x,r.y,r.z||0)}this.setAttribute(`position`,new dr(t,3))}else{let n=Math.min(e.length,t.count);for(let r=0;r<n;r++){let n=e[r];t.setXYZ(r,n.x,n.y,n.z||0)}e.length>t.count&&L(`BufferGeometry: Buffer size too small for points data. Use .dispose() and create a new geometry.`),t.needsUpdate=!0}return this}computeBoundingBox(){this.boundingBox===null&&(this.boundingBox=new zn);let e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){R(`BufferGeometry.computeBoundingBox(): GLBufferAttribute requires a manual bounding box.`,this),this.boundingBox.set(new V(-1/0,-1/0,-1/0),new V(1/0,1/0,1/0));return}if(e!==void 0){if(this.boundingBox.setFromBufferAttribute(e),t)for(let e=0,n=t.length;e<n;e++){let n=t[e];br.setFromBufferAttribute(n),this.morphTargetsRelative?(Sr.addVectors(this.boundingBox.min,br.min),this.boundingBox.expandByPoint(Sr),Sr.addVectors(this.boundingBox.max,br.max),this.boundingBox.expandByPoint(Sr)):(this.boundingBox.expandByPoint(br.min),this.boundingBox.expandByPoint(br.max))}}else this.boundingBox.makeEmpty();(isNaN(this.boundingBox.min.x)||isNaN(this.boundingBox.min.y)||isNaN(this.boundingBox.min.z))&&R(`BufferGeometry.computeBoundingBox(): Computed min/max have NaN values. The "position" attribute is likely to have NaN values.`,this)}computeBoundingSphere(){this.boundingSphere===null&&(this.boundingSphere=new hr);let e=this.attributes.position,t=this.morphAttributes.position;if(e&&e.isGLBufferAttribute){R(`BufferGeometry.computeBoundingSphere(): GLBufferAttribute requires a manual bounding sphere.`,this),this.boundingSphere.set(new V,1/0);return}if(e){let n=this.boundingSphere.center;if(br.setFromBufferAttribute(e),t)for(let e=0,n=t.length;e<n;e++){let n=t[e];xr.setFromBufferAttribute(n),this.morphTargetsRelative?(Sr.addVectors(br.min,xr.min),br.expandByPoint(Sr),Sr.addVectors(br.max,xr.max),br.expandByPoint(Sr)):(br.expandByPoint(xr.min),br.expandByPoint(xr.max))}br.getCenter(n);let r=0;for(let t=0,i=e.count;t<i;t++)Sr.fromBufferAttribute(e,t),r=Math.max(r,n.distanceToSquared(Sr));if(t)for(let i=0,a=t.length;i<a;i++){let a=t[i],o=this.morphTargetsRelative;for(let t=0,i=a.count;t<i;t++)Sr.fromBufferAttribute(a,t),o&&(yr.fromBufferAttribute(e,t),Sr.add(yr)),r=Math.max(r,n.distanceToSquared(Sr))}this.boundingSphere.radius=Math.sqrt(r),isNaN(this.boundingSphere.radius)&&R(`BufferGeometry.computeBoundingSphere(): Computed radius is NaN. The "position" attribute is likely to have NaN values.`,this)}}computeTangents(){let e=this.index,t=this.attributes;if(e===null||t.position===void 0||t.normal===void 0||t.uv===void 0){R(`BufferGeometry: .computeTangents() failed. Missing required attributes (index, position, normal or uv)`);return}let n=t.position,r=t.normal,i=t.uv,a=this.getAttribute(`tangent`);(a===void 0||a.count!==n.count)&&(a=new cr(new Float32Array(4*n.count),4),this.setAttribute(`tangent`,a));let o=[],s=[];for(let e=0;e<n.count;e++)o[e]=new V,s[e]=new V;let c=new V,l=new V,u=new V,d=new B,f=new B,p=new B,m=new V,h=new V;function g(e,t,r){c.fromBufferAttribute(n,e),l.fromBufferAttribute(n,t),u.fromBufferAttribute(n,r),d.fromBufferAttribute(i,e),f.fromBufferAttribute(i,t),p.fromBufferAttribute(i,r),l.sub(c),u.sub(c),f.sub(d),p.sub(d);let a=1/(f.x*p.y-p.x*f.y);isFinite(a)&&(m.copy(l).multiplyScalar(p.y).addScaledVector(u,-f.y).multiplyScalar(a),h.copy(u).multiplyScalar(f.x).addScaledVector(l,-p.x).multiplyScalar(a),o[e].add(m),o[t].add(m),o[r].add(m),s[e].add(h),s[t].add(h),s[r].add(h))}let _=this.groups;_.length===0&&(_=[{start:0,count:e.count}]);for(let t=0,n=_.length;t<n;++t){let n=_[t],r=n.start,i=n.count;for(let t=r,n=r+i;t<n;t+=3)g(e.getX(t+0),e.getX(t+1),e.getX(t+2))}let v=new V,y=new V,b=new V,x=new V;function S(e){b.fromBufferAttribute(r,e),x.copy(b);let t=o[e];v.copy(t),v.sub(b.multiplyScalar(b.dot(t))).normalize(),y.crossVectors(x,t);let n=y.dot(s[e])<0?-1:1;a.setXYZW(e,v.x,v.y,v.z,n)}for(let t=0,n=_.length;t<n;++t){let n=_[t],r=n.start,i=n.count;for(let t=r,n=r+i;t<n;t+=3)S(e.getX(t+0)),S(e.getX(t+1)),S(e.getX(t+2))}this._transformed=!0}computeVertexNormals(){let e=this.index,t=this.getAttribute(`position`);if(t!==void 0){let n=this.getAttribute(`normal`);if(n===void 0||n.count!==t.count)n=new cr(new Float32Array(t.count*3),3),this.setAttribute(`normal`,n);else for(let e=0,t=n.count;e<t;e++)n.setXYZ(e,0,0,0);let r=new V,i=new V,a=new V,o=new V,s=new V,c=new V,l=new V,u=new V;if(e)for(let d=0,f=e.count;d<f;d+=3){let f=e.getX(d+0),p=e.getX(d+1),m=e.getX(d+2);r.fromBufferAttribute(t,f),i.fromBufferAttribute(t,p),a.fromBufferAttribute(t,m),l.subVectors(a,i),u.subVectors(r,i),l.cross(u),o.fromBufferAttribute(n,f),s.fromBufferAttribute(n,p),c.fromBufferAttribute(n,m),o.add(l),s.add(l),c.add(l),n.setXYZ(f,o.x,o.y,o.z),n.setXYZ(p,s.x,s.y,s.z),n.setXYZ(m,c.x,c.y,c.z)}else for(let e=0,o=t.count;e<o;e+=3)r.fromBufferAttribute(t,e+0),i.fromBufferAttribute(t,e+1),a.fromBufferAttribute(t,e+2),l.subVectors(a,i),u.subVectors(r,i),l.cross(u),n.setXYZ(e+0,l.x,l.y,l.z),n.setXYZ(e+1,l.x,l.y,l.z),n.setXYZ(e+2,l.x,l.y,l.z);this.normalizeNormals(),n.needsUpdate=!0}}normalizeNormals(){let e=this.attributes.normal;for(let t=0,n=e.count;t<n;t++)Sr.fromBufferAttribute(e,t),Sr.normalize(),e.setXYZ(t,Sr.x,Sr.y,Sr.z)}toNonIndexed(){function t(e,t){let n=e.array,r=e.itemSize,i=e.normalized,a=new n.constructor(t.length*r),o=0,s=0;for(let i=0,c=t.length;i<c;i++){o=e.isInterleavedBufferAttribute?t[i]*e.data.stride+e.offset:t[i]*r;for(let e=0;e<r;e++)a[s++]=n[o++]}return new cr(a,r,i)}if(this.index===null)return L(`BufferGeometry.toNonIndexed(): BufferGeometry is already non-indexed.`),this;let n=new e,r=this.index.array,i=this.attributes;for(let e in i){let a=i[e],o=t(a,r);n.setAttribute(e,o)}let a=this.morphAttributes;for(let e in a){let i=[],o=a[e];for(let e=0,n=o.length;e<n;e++){let n=o[e],a=t(n,r);i.push(a)}n.morphAttributes[e]=i}n.morphTargetsRelative=this.morphTargetsRelative;let o=this.groups;for(let e=0,t=o.length;e<t;e++){let t=o[e];n.addGroup(t.start,t.count,t.materialIndex)}return n}toJSON(){let e={metadata:{version:4.7,type:`BufferGeometry`,generator:`BufferGeometry.toJSON`}};if(e.uuid=this.uuid,e.type=this.parameters!==void 0&&this._transformed===!0?`BufferGeometry`:this.type,this.name!==``&&(e.name=this.name),Object.keys(this.userData).length>0&&(e.userData=this.userData),this.parameters!==void 0&&this._transformed!==!0){let t=this.parameters;for(let n in t)t[n]!==void 0&&(e[n]=t[n]);return e}e.data={attributes:{}};let t=this.index;t!==null&&(e.data.index={type:t.array.constructor.name,array:Array.prototype.slice.call(t.array)});let n=this.attributes;for(let t in n){let r=n[t];e.data.attributes[t]=r.toJSON(e.data)}let r={},i=!1;for(let t in this.morphAttributes){let n=this.morphAttributes[t],a=[];for(let t=0,r=n.length;t<r;t++){let r=n[t];a.push(r.toJSON(e.data))}a.length>0&&(r[t]=a,i=!0)}i&&(e.data.morphAttributes=r,e.data.morphTargetsRelative=this.morphTargetsRelative);let a=this.groups;a.length>0&&(e.data.groups=JSON.parse(JSON.stringify(a)));let o=this.boundingSphere;return o!==null&&(e.data.boundingSphere=o.toJSON()),e}clone(){return new this.constructor().copy(this)}copy(e){this.index=null,this.attributes={},this.morphAttributes={},this.groups=[],this.boundingBox=null,this.boundingSphere=null;let t={};this.name=e.name;let n=e.index;n!==null&&this.setIndex(n.clone());let r=e.attributes;for(let e in r){let n=r[e];this.setAttribute(e,n.clone(t))}let i=e.morphAttributes;for(let e in i){let n=[],r=i[e];for(let e=0,i=r.length;e<i;e++)n.push(r[e].clone(t));this.morphAttributes[e]=n}this.morphTargetsRelative=e.morphTargetsRelative;let a=e.groups;for(let e=0,t=a.length;e<t;e++){let t=a[e];this.addGroup(t.start,t.count,t.materialIndex)}let o=e.boundingBox;o!==null&&(this.boundingBox=o.clone());let s=e.boundingSphere;return s!==null&&(this.boundingSphere=s.clone()),this.drawRange.start=e.drawRange.start,this.drawRange.count=e.drawRange.count,this.userData=e.userData,this._transformed=e._transformed,this}dispose(){this.dispatchEvent({type:`dispose`})}},wr=0,Tr=class extends ct{constructor(){super(),this.isMaterial=!0,Object.defineProperty(this,"id",{value:wr++}),this.uuid=ft(),this.name=``,this.type=`Material`,this.blending=1,this.side=0,this.vertexColors=!1,this.opacity=1,this.transparent=!1,this.alphaHash=!1,this.blendSrc=204,this.blendDst=205,this.blendEquation=100,this.blendSrcAlpha=null,this.blendDstAlpha=null,this.blendEquationAlpha=null,this.blendColor=new W(0,0,0),this.blendAlpha=0,this.depthFunc=3,this.depthTest=!0,this.depthWrite=!0,this.stencilWriteMask=255,this.stencilFunc=519,this.stencilRef=0,this.stencilFuncMask=255,this.stencilFail=Je,this.stencilZFail=Je,this.stencilZPass=Je,this.stencilWrite=!1,this.clippingPlanes=null,this.clipIntersection=!1,this.clipShadows=!1,this.shadowSide=null,this.colorWrite=!0,this.precision=null,this.polygonOffset=!1,this.polygonOffsetFactor=0,this.polygonOffsetUnits=0,this.dithering=!1,this.alphaToCoverage=!1,this.premultipliedAlpha=!1,this.forceSinglePass=!1,this.allowOverride=!0,this.visible=!0,this.toneMapped=!0,this.userData={},this.version=0,this._alphaTest=0}get alphaTest(){return this._alphaTest}set alphaTest(e){this._alphaTest>0!=e>0&&this.version++,this._alphaTest=e}onBeforeRender(){}onBeforeCompile(){}customProgramCacheKey(){return this.onBeforeCompile.toString()}setValues(e){if(e!==void 0)for(let t in e){let n=e[t];if(n===void 0){L(`Material: parameter '${t}' has value of undefined.`);continue}let r=this[t];if(r===void 0){L(`Material: '${t}' is not a property of THREE.${this.type}.`);continue}r&&r.isColor?r.set(n):r&&r.isVector2&&n&&n.isVector2||r&&r.isEuler&&n&&n.isEuler||r&&r.isVector3&&n&&n.isVector3?r.copy(n):this[t]=n}}toJSON(e){let t=e===void 0||typeof e==`string`;t&&(e={textures:{},images:{}});let n={metadata:{version:4.7,type:`Material`,generator:`Material.toJSON`}};n.uuid=this.uuid,n.type=this.type,this.name!==``&&(n.name=this.name),this.color&&this.color.isColor&&(n.color=this.color.getHex()),this.roughness!==void 0&&(n.roughness=this.roughness),this.metalness!==void 0&&(n.metalness=this.metalness),this.sheen!==void 0&&(n.sheen=this.sheen),this.sheenColor&&this.sheenColor.isColor&&(n.sheenColor=this.sheenColor.getHex()),this.sheenRoughness!==void 0&&(n.sheenRoughness=this.sheenRoughness),this.emissive&&this.emissive.isColor&&(n.emissive=this.emissive.getHex()),this.emissiveIntensity!==void 0&&this.emissiveIntensity!==1&&(n.emissiveIntensity=this.emissiveIntensity),this.specular&&this.specular.isColor&&(n.specular=this.specular.getHex()),this.specularIntensity!==void 0&&(n.specularIntensity=this.specularIntensity),this.specularColor&&this.specularColor.isColor&&(n.specularColor=this.specularColor.getHex()),this.shininess!==void 0&&(n.shininess=this.shininess),this.clearcoat!==void 0&&(n.clearcoat=this.clearcoat),this.clearcoatRoughness!==void 0&&(n.clearcoatRoughness=this.clearcoatRoughness),this.clearcoatMap&&this.clearcoatMap.isTexture&&(n.clearcoatMap=this.clearcoatMap.toJSON(e).uuid),this.clearcoatRoughnessMap&&this.clearcoatRoughnessMap.isTexture&&(n.clearcoatRoughnessMap=this.clearcoatRoughnessMap.toJSON(e).uuid),this.clearcoatNormalMap&&this.clearcoatNormalMap.isTexture&&(n.clearcoatNormalMap=this.clearcoatNormalMap.toJSON(e).uuid,n.clearcoatNormalScale=this.clearcoatNormalScale.toArray()),this.sheenColorMap&&this.sheenColorMap.isTexture&&(n.sheenColorMap=this.sheenColorMap.toJSON(e).uuid),this.sheenRoughnessMap&&this.sheenRoughnessMap.isTexture&&(n.sheenRoughnessMap=this.sheenRoughnessMap.toJSON(e).uuid),this.dispersion!==void 0&&(n.dispersion=this.dispersion),this.iridescence!==void 0&&(n.iridescence=this.iridescence),this.iridescenceIOR!==void 0&&(n.iridescenceIOR=this.iridescenceIOR),this.iridescenceThicknessRange!==void 0&&(n.iridescenceThicknessRange=this.iridescenceThicknessRange),this.iridescenceMap&&this.iridescenceMap.isTexture&&(n.iridescenceMap=this.iridescenceMap.toJSON(e).uuid),this.iridescenceThicknessMap&&this.iridescenceThicknessMap.isTexture&&(n.iridescenceThicknessMap=this.iridescenceThicknessMap.toJSON(e).uuid),this.anisotropy!==void 0&&(n.anisotropy=this.anisotropy),this.anisotropyRotation!==void 0&&(n.anisotropyRotation=this.anisotropyRotation),this.anisotropyMap&&this.anisotropyMap.isTexture&&(n.anisotropyMap=this.anisotropyMap.toJSON(e).uuid),this.map&&this.map.isTexture&&(n.map=this.map.toJSON(e).uuid),this.matcap&&this.matcap.isTexture&&(n.matcap=this.matcap.toJSON(e).uuid),this.alphaMap&&this.alphaMap.isTexture&&(n.alphaMap=this.alphaMap.toJSON(e).uuid),this.lightMap&&this.lightMap.isTexture&&(n.lightMap=this.lightMap.toJSON(e).uuid,n.lightMapIntensity=this.lightMapIntensity),this.aoMap&&this.aoMap.isTexture&&(n.aoMap=this.aoMap.toJSON(e).uuid,n.aoMapIntensity=this.aoMapIntensity),this.bumpMap&&this.bumpMap.isTexture&&(n.bumpMap=this.bumpMap.toJSON(e).uuid,n.bumpScale=this.bumpScale),this.normalMap&&this.normalMap.isTexture&&(n.normalMap=this.normalMap.toJSON(e).uuid,n.normalMapType=this.normalMapType,n.normalScale=this.normalScale.toArray()),this.displacementMap&&this.displacementMap.isTexture&&(n.displacementMap=this.displacementMap.toJSON(e).uuid,n.displacementScale=this.displacementScale,n.displacementBias=this.displacementBias),this.roughnessMap&&this.roughnessMap.isTexture&&(n.roughnessMap=this.roughnessMap.toJSON(e).uuid),this.metalnessMap&&this.metalnessMap.isTexture&&(n.metalnessMap=this.metalnessMap.toJSON(e).uuid),this.emissiveMap&&this.emissiveMap.isTexture&&(n.emissiveMap=this.emissiveMap.toJSON(e).uuid),this.specularMap&&this.specularMap.isTexture&&(n.specularMap=this.specularMap.toJSON(e).uuid),this.specularIntensityMap&&this.specularIntensityMap.isTexture&&(n.specularIntensityMap=this.specularIntensityMap.toJSON(e).uuid),this.specularColorMap&&this.specularColorMap.isTexture&&(n.specularColorMap=this.specularColorMap.toJSON(e).uuid),this.envMap&&this.envMap.isTexture&&(n.envMap=this.envMap.toJSON(e).uuid,this.combine!==void 0&&(n.combine=this.combine)),this.envMapRotation!==void 0&&(n.envMapRotation=this.envMapRotation.toArray()),this.envMapIntensity!==void 0&&(n.envMapIntensity=this.envMapIntensity),this.reflectivity!==void 0&&(n.reflectivity=this.reflectivity),this.refractionRatio!==void 0&&(n.refractionRatio=this.refractionRatio),this.gradientMap&&this.gradientMap.isTexture&&(n.gradientMap=this.gradientMap.toJSON(e).uuid),this.transmission!==void 0&&(n.transmission=this.transmission),this.transmissionMap&&this.transmissionMap.isTexture&&(n.transmissionMap=this.transmissionMap.toJSON(e).uuid),this.thickness!==void 0&&(n.thickness=this.thickness),this.thicknessMap&&this.thicknessMap.isTexture&&(n.thicknessMap=this.thicknessMap.toJSON(e).uuid),this.attenuationDistance!==void 0&&this.attenuationDistance!==1/0&&(n.attenuationDistance=this.attenuationDistance),this.attenuationColor!==void 0&&(n.attenuationColor=this.attenuationColor.getHex()),this.size!==void 0&&(n.size=this.size),this.shadowSide!==null&&(n.shadowSide=this.shadowSide),this.sizeAttenuation!==void 0&&(n.sizeAttenuation=this.sizeAttenuation),this.blending!==1&&(n.blending=this.blending),this.side!==0&&(n.side=this.side),this.vertexColors===!0&&(n.vertexColors=!0),this.opacity<1&&(n.opacity=this.opacity),this.transparent===!0&&(n.transparent=!0),this.blendSrc!==204&&(n.blendSrc=this.blendSrc),this.blendDst!==205&&(n.blendDst=this.blendDst),this.blendEquation!==100&&(n.blendEquation=this.blendEquation),this.blendSrcAlpha!==null&&(n.blendSrcAlpha=this.blendSrcAlpha),this.blendDstAlpha!==null&&(n.blendDstAlpha=this.blendDstAlpha),this.blendEquationAlpha!==null&&(n.blendEquationAlpha=this.blendEquationAlpha),this.blendColor&&this.blendColor.isColor&&(n.blendColor=this.blendColor.getHex()),this.blendAlpha!==0&&(n.blendAlpha=this.blendAlpha),this.depthFunc!==3&&(n.depthFunc=this.depthFunc),this.depthTest===!1&&(n.depthTest=this.depthTest),this.depthWrite===!1&&(n.depthWrite=this.depthWrite),this.colorWrite===!1&&(n.colorWrite=this.colorWrite),this.stencilWriteMask!==255&&(n.stencilWriteMask=this.stencilWriteMask),this.stencilFunc!==519&&(n.stencilFunc=this.stencilFunc),this.stencilRef!==0&&(n.stencilRef=this.stencilRef),this.stencilFuncMask!==255&&(n.stencilFuncMask=this.stencilFuncMask),this.stencilFail!==7680&&(n.stencilFail=this.stencilFail),this.stencilZFail!==7680&&(n.stencilZFail=this.stencilZFail),this.stencilZPass!==7680&&(n.stencilZPass=this.stencilZPass),this.stencilWrite===!0&&(n.stencilWrite=this.stencilWrite),this.rotation!==void 0&&this.rotation!==0&&(n.rotation=this.rotation),this.polygonOffset===!0&&(n.polygonOffset=!0),this.polygonOffsetFactor!==0&&(n.polygonOffsetFactor=this.polygonOffsetFactor),this.polygonOffsetUnits!==0&&(n.polygonOffsetUnits=this.polygonOffsetUnits),this.linewidth!==void 0&&this.linewidth!==1&&(n.linewidth=this.linewidth),this.dashSize!==void 0&&(n.dashSize=this.dashSize),this.gapSize!==void 0&&(n.gapSize=this.gapSize),this.scale!==void 0&&(n.scale=this.scale),this.dithering===!0&&(n.dithering=!0),this.alphaTest>0&&(n.alphaTest=this.alphaTest),this.alphaHash===!0&&(n.alphaHash=!0),this.alphaToCoverage===!0&&(n.alphaToCoverage=!0),this.premultipliedAlpha===!0&&(n.premultipliedAlpha=!0),this.forceSinglePass===!0&&(n.forceSinglePass=!0),this.allowOverride===!1&&(n.allowOverride=!1),this.wireframe===!0&&(n.wireframe=!0),this.wireframeLinewidth>1&&(n.wireframeLinewidth=this.wireframeLinewidth),this.wireframeLinecap!==`round`&&(n.wireframeLinecap=this.wireframeLinecap),this.wireframeLinejoin!==`round`&&(n.wireframeLinejoin=this.wireframeLinejoin),this.flatShading===!0&&(n.flatShading=!0),this.visible===!1&&(n.visible=!1),this.toneMapped===!1&&(n.toneMapped=!1),this.fog===!1&&(n.fog=!1),Object.keys(this.userData).length>0&&(n.userData=this.userData);function r(e){let t=[];for(let n in e){let r=e[n];delete r.metadata,t.push(r)}return t}if(t){let t=r(e.textures),i=r(e.images);t.length>0&&(n.textures=t),i.length>0&&(n.images=i)}return n}fromJSON(e,t){if(e.uuid!==void 0&&(this.uuid=e.uuid),e.name!==void 0&&(this.name=e.name),e.color!==void 0&&this.color!==void 0&&this.color.setHex(e.color),e.roughness!==void 0&&(this.roughness=e.roughness),e.metalness!==void 0&&(this.metalness=e.metalness),e.sheen!==void 0&&(this.sheen=e.sheen),e.sheenColor!==void 0&&(this.sheenColor=new W().setHex(e.sheenColor)),e.sheenRoughness!==void 0&&(this.sheenRoughness=e.sheenRoughness),e.emissive!==void 0&&this.emissive!==void 0&&this.emissive.setHex(e.emissive),e.specular!==void 0&&this.specular!==void 0&&this.specular.setHex(e.specular),e.specularIntensity!==void 0&&(this.specularIntensity=e.specularIntensity),e.specularColor!==void 0&&this.specularColor!==void 0&&this.specularColor.setHex(e.specularColor),e.shininess!==void 0&&(this.shininess=e.shininess),e.clearcoat!==void 0&&(this.clearcoat=e.clearcoat),e.clearcoatRoughness!==void 0&&(this.clearcoatRoughness=e.clearcoatRoughness),e.dispersion!==void 0&&(this.dispersion=e.dispersion),e.iridescence!==void 0&&(this.iridescence=e.iridescence),e.iridescenceIOR!==void 0&&(this.iridescenceIOR=e.iridescenceIOR),e.iridescenceThicknessRange!==void 0&&(this.iridescenceThicknessRange=e.iridescenceThicknessRange),e.transmission!==void 0&&(this.transmission=e.transmission),e.thickness!==void 0&&(this.thickness=e.thickness),e.attenuationDistance!==void 0&&(this.attenuationDistance=e.attenuationDistance),e.attenuationColor!==void 0&&this.attenuationColor!==void 0&&this.attenuationColor.setHex(e.attenuationColor),e.anisotropy!==void 0&&(this.anisotropy=e.anisotropy),e.anisotropyRotation!==void 0&&(this.anisotropyRotation=e.anisotropyRotation),e.fog!==void 0&&(this.fog=e.fog),e.flatShading!==void 0&&(this.flatShading=e.flatShading),e.blending!==void 0&&(this.blending=e.blending),e.combine!==void 0&&(this.combine=e.combine),e.side!==void 0&&(this.side=e.side),e.shadowSide!==void 0&&(this.shadowSide=e.shadowSide),e.opacity!==void 0&&(this.opacity=e.opacity),e.transparent!==void 0&&(this.transparent=e.transparent),e.alphaTest!==void 0&&(this.alphaTest=e.alphaTest),e.alphaHash!==void 0&&(this.alphaHash=e.alphaHash),e.depthFunc!==void 0&&(this.depthFunc=e.depthFunc),e.depthTest!==void 0&&(this.depthTest=e.depthTest),e.depthWrite!==void 0&&(this.depthWrite=e.depthWrite),e.colorWrite!==void 0&&(this.colorWrite=e.colorWrite),e.blendSrc!==void 0&&(this.blendSrc=e.blendSrc),e.blendDst!==void 0&&(this.blendDst=e.blendDst),e.blendEquation!==void 0&&(this.blendEquation=e.blendEquation),e.blendSrcAlpha!==void 0&&(this.blendSrcAlpha=e.blendSrcAlpha),e.blendDstAlpha!==void 0&&(this.blendDstAlpha=e.blendDstAlpha),e.blendEquationAlpha!==void 0&&(this.blendEquationAlpha=e.blendEquationAlpha),e.blendColor!==void 0&&this.blendColor!==void 0&&this.blendColor.setHex(e.blendColor),e.blendAlpha!==void 0&&(this.blendAlpha=e.blendAlpha),e.stencilWriteMask!==void 0&&(this.stencilWriteMask=e.stencilWriteMask),e.stencilFunc!==void 0&&(this.stencilFunc=e.stencilFunc),e.stencilRef!==void 0&&(this.stencilRef=e.stencilRef),e.stencilFuncMask!==void 0&&(this.stencilFuncMask=e.stencilFuncMask),e.stencilFail!==void 0&&(this.stencilFail=e.stencilFail),e.stencilZFail!==void 0&&(this.stencilZFail=e.stencilZFail),e.stencilZPass!==void 0&&(this.stencilZPass=e.stencilZPass),e.stencilWrite!==void 0&&(this.stencilWrite=e.stencilWrite),e.wireframe!==void 0&&(this.wireframe=e.wireframe),e.wireframeLinewidth!==void 0&&(this.wireframeLinewidth=e.wireframeLinewidth),e.wireframeLinecap!==void 0&&(this.wireframeLinecap=e.wireframeLinecap),e.wireframeLinejoin!==void 0&&(this.wireframeLinejoin=e.wireframeLinejoin),e.rotation!==void 0&&(this.rotation=e.rotation),e.linewidth!==void 0&&(this.linewidth=e.linewidth),e.dashSize!==void 0&&(this.dashSize=e.dashSize),e.gapSize!==void 0&&(this.gapSize=e.gapSize),e.scale!==void 0&&(this.scale=e.scale),e.polygonOffset!==void 0&&(this.polygonOffset=e.polygonOffset),e.polygonOffsetFactor!==void 0&&(this.polygonOffsetFactor=e.polygonOffsetFactor),e.polygonOffsetUnits!==void 0&&(this.polygonOffsetUnits=e.polygonOffsetUnits),e.dithering!==void 0&&(this.dithering=e.dithering),e.alphaToCoverage!==void 0&&(this.alphaToCoverage=e.alphaToCoverage),e.premultipliedAlpha!==void 0&&(this.premultipliedAlpha=e.premultipliedAlpha),e.forceSinglePass!==void 0&&(this.forceSinglePass=e.forceSinglePass),e.allowOverride!==void 0&&(this.allowOverride=e.allowOverride),e.visible!==void 0&&(this.visible=e.visible),e.toneMapped!==void 0&&(this.toneMapped=e.toneMapped),e.userData!==void 0&&(this.userData=e.userData),e.vertexColors!==void 0&&(typeof e.vertexColors==`number`?this.vertexColors=e.vertexColors>0:this.vertexColors=e.vertexColors),e.size!==void 0&&(this.size=e.size),e.sizeAttenuation!==void 0&&(this.sizeAttenuation=e.sizeAttenuation),e.map!==void 0&&(this.map=t[e.map]||null),e.matcap!==void 0&&(this.matcap=t[e.matcap]||null),e.alphaMap!==void 0&&(this.alphaMap=t[e.alphaMap]||null),e.bumpMap!==void 0&&(this.bumpMap=t[e.bumpMap]||null),e.bumpScale!==void 0&&(this.bumpScale=e.bumpScale),e.normalMap!==void 0&&(this.normalMap=t[e.normalMap]||null),e.normalMapType!==void 0&&(this.normalMapType=e.normalMapType),e.normalScale!==void 0){let t=e.normalScale;Array.isArray(t)===!1&&(t=[t,t]),this.normalScale=new B().fromArray(t)}return e.displacementMap!==void 0&&(this.displacementMap=t[e.displacementMap]||null),e.displacementScale!==void 0&&(this.displacementScale=e.displacementScale),e.displacementBias!==void 0&&(this.displacementBias=e.displacementBias),e.roughnessMap!==void 0&&(this.roughnessMap=t[e.roughnessMap]||null),e.metalnessMap!==void 0&&(this.metalnessMap=t[e.metalnessMap]||null),e.emissiveMap!==void 0&&(this.emissiveMap=t[e.emissiveMap]||null),e.emissiveIntensity!==void 0&&(this.emissiveIntensity=e.emissiveIntensity),e.specularMap!==void 0&&(this.specularMap=t[e.specularMap]||null),e.specularIntensityMap!==void 0&&(this.specularIntensityMap=t[e.specularIntensityMap]||null),e.specularColorMap!==void 0&&(this.specularColorMap=t[e.specularColorMap]||null),e.envMap!==void 0&&(this.envMap=t[e.envMap]||null),e.envMapRotation!==void 0&&this.envMapRotation.fromArray(e.envMapRotation),e.envMapIntensity!==void 0&&(this.envMapIntensity=e.envMapIntensity),e.reflectivity!==void 0&&(this.reflectivity=e.reflectivity),e.refractionRatio!==void 0&&(this.refractionRatio=e.refractionRatio),e.lightMap!==void 0&&(this.lightMap=t[e.lightMap]||null),e.lightMapIntensity!==void 0&&(this.lightMapIntensity=e.lightMapIntensity),e.aoMap!==void 0&&(this.aoMap=t[e.aoMap]||null),e.aoMapIntensity!==void 0&&(this.aoMapIntensity=e.aoMapIntensity),e.gradientMap!==void 0&&(this.gradientMap=t[e.gradientMap]||null),e.clearcoatMap!==void 0&&(this.clearcoatMap=t[e.clearcoatMap]||null),e.clearcoatRoughnessMap!==void 0&&(this.clearcoatRoughnessMap=t[e.clearcoatRoughnessMap]||null),e.clearcoatNormalMap!==void 0&&(this.clearcoatNormalMap=t[e.clearcoatNormalMap]||null),e.clearcoatNormalScale!==void 0&&(this.clearcoatNormalScale=new B().fromArray(e.clearcoatNormalScale)),e.iridescenceMap!==void 0&&(this.iridescenceMap=t[e.iridescenceMap]||null),e.iridescenceThicknessMap!==void 0&&(this.iridescenceThicknessMap=t[e.iridescenceThicknessMap]||null),e.transmissionMap!==void 0&&(this.transmissionMap=t[e.transmissionMap]||null),e.thicknessMap!==void 0&&(this.thicknessMap=t[e.thicknessMap]||null),e.anisotropyMap!==void 0&&(this.anisotropyMap=t[e.anisotropyMap]||null),e.sheenColorMap!==void 0&&(this.sheenColorMap=t[e.sheenColorMap]||null),e.sheenRoughnessMap!==void 0&&(this.sheenRoughnessMap=t[e.sheenRoughnessMap]||null),this}clone(){return new this.constructor().copy(this)}copy(e){this.name=e.name,this.blending=e.blending,this.side=e.side,this.vertexColors=e.vertexColors,this.opacity=e.opacity,this.transparent=e.transparent,this.blendSrc=e.blendSrc,this.blendDst=e.blendDst,this.blendEquation=e.blendEquation,this.blendSrcAlpha=e.blendSrcAlpha,this.blendDstAlpha=e.blendDstAlpha,this.blendEquationAlpha=e.blendEquationAlpha,this.blendColor.copy(e.blendColor),this.blendAlpha=e.blendAlpha,this.depthFunc=e.depthFunc,this.depthTest=e.depthTest,this.depthWrite=e.depthWrite,this.stencilWriteMask=e.stencilWriteMask,this.stencilFunc=e.stencilFunc,this.stencilRef=e.stencilRef,this.stencilFuncMask=e.stencilFuncMask,this.stencilFail=e.stencilFail,this.stencilZFail=e.stencilZFail,this.stencilZPass=e.stencilZPass,this.stencilWrite=e.stencilWrite;let t=e.clippingPlanes,n=null;if(t!==null){let e=t.length;n=Array(e);for(let r=0;r!==e;++r)n[r]=t[r].clone()}return this.clippingPlanes=n,this.clipIntersection=e.clipIntersection,this.clipShadows=e.clipShadows,this.shadowSide=e.shadowSide,this.colorWrite=e.colorWrite,this.precision=e.precision,this.polygonOffset=e.polygonOffset,this.polygonOffsetFactor=e.polygonOffsetFactor,this.polygonOffsetUnits=e.polygonOffsetUnits,this.dithering=e.dithering,this.alphaTest=e.alphaTest,this.alphaHash=e.alphaHash,this.alphaToCoverage=e.alphaToCoverage,this.premultipliedAlpha=e.premultipliedAlpha,this.forceSinglePass=e.forceSinglePass,this.allowOverride=e.allowOverride,this.visible=e.visible,this.toneMapped=e.toneMapped,this.userData=JSON.parse(JSON.stringify(e.userData)),this}dispose(){this.dispatchEvent({type:`dispose`})}set needsUpdate(e){e===!0&&this.version++}},Er=new V,Dr=new V,Or=new V,kr=new V,Ar=new V,jr=new V,Mr=new V,Nr=class{constructor(e=new V,t=new V(0,0,-1)){this.origin=e,this.direction=t}set(e,t){return this.origin.copy(e),this.direction.copy(t),this}copy(e){return this.origin.copy(e.origin),this.direction.copy(e.direction),this}at(e,t){return t.copy(this.origin).addScaledVector(this.direction,e)}lookAt(e){return this.direction.copy(e).sub(this.origin).normalize(),this}recast(e){return this.origin.copy(this.at(e,Er)),this}closestPointToPoint(e,t){t.subVectors(e,this.origin);let n=t.dot(this.direction);return n<0?t.copy(this.origin):t.copy(this.origin).addScaledVector(this.direction,n)}distanceToPoint(e){return Math.sqrt(this.distanceSqToPoint(e))}distanceSqToPoint(e){let t=Er.subVectors(e,this.origin).dot(this.direction);return t<0?this.origin.distanceToSquared(e):(Er.copy(this.origin).addScaledVector(this.direction,t),Er.distanceToSquared(e))}distanceSqToSegment(e,t,n,r){Dr.copy(e).add(t).multiplyScalar(.5),Or.copy(t).sub(e).normalize(),kr.copy(this.origin).sub(Dr);let i=e.distanceTo(t)*.5,a=-this.direction.dot(Or),o=kr.dot(this.direction),s=-kr.dot(Or),c=kr.lengthSq(),l=Math.abs(1-a*a),u,d,f,p;if(l>0)if(u=a*s-o,d=a*o-s,p=i*l,u>=0)if(d>=-p)if(d<=p){let e=1/l;u*=e,d*=e,f=u*(u+a*d+2*o)+d*(a*u+d+2*s)+c}else d=i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;else d=-i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;else d<=-p?(u=Math.max(0,-(-a*i+o)),d=u>0?-i:Math.min(Math.max(-i,-s),i),f=-u*u+d*(d+2*s)+c):d<=p?(u=0,d=Math.min(Math.max(-i,-s),i),f=d*(d+2*s)+c):(u=Math.max(0,-(a*i+o)),d=u>0?i:Math.min(Math.max(-i,-s),i),f=-u*u+d*(d+2*s)+c);else d=a>0?-i:i,u=Math.max(0,-(a*d+o)),f=-u*u+d*(d+2*s)+c;return n&&n.copy(this.origin).addScaledVector(this.direction,u),r&&r.copy(Dr).addScaledVector(Or,d),f}intersectSphere(e,t){Er.subVectors(e.center,this.origin);let n=Er.dot(this.direction),r=Er.dot(Er)-n*n,i=e.radius*e.radius;if(r>i)return null;let a=Math.sqrt(i-r),o=n-a,s=n+a;return s<0?null:o<0?this.at(s,t):this.at(o,t)}intersectsSphere(e){return e.radius<0?!1:this.distanceSqToPoint(e.center)<=e.radius*e.radius}distanceToPlane(e){let t=e.normal.dot(this.direction);if(t===0)return e.distanceToPoint(this.origin)===0?0:null;let n=-(this.origin.dot(e.normal)+e.constant)/t;return n>=0?n:null}intersectPlane(e,t){let n=this.distanceToPlane(e);return n===null?null:this.at(n,t)}intersectsPlane(e){let t=e.distanceToPoint(this.origin);return t===0||e.normal.dot(this.direction)*t<0}intersectBox(e,t){let n,r,i,a,o,s,c=1/this.direction.x,l=1/this.direction.y,u=1/this.direction.z,d=this.origin;return c>=0?(n=(e.min.x-d.x)*c,r=(e.max.x-d.x)*c):(n=(e.max.x-d.x)*c,r=(e.min.x-d.x)*c),l>=0?(i=(e.min.y-d.y)*l,a=(e.max.y-d.y)*l):(i=(e.max.y-d.y)*l,a=(e.min.y-d.y)*l),n>a||i>r||((i>n||isNaN(n))&&(n=i),(a<r||isNaN(r))&&(r=a),u>=0?(o=(e.min.z-d.z)*u,s=(e.max.z-d.z)*u):(o=(e.max.z-d.z)*u,s=(e.min.z-d.z)*u),n>s||o>r)||((o>n||n!==n)&&(n=o),(s<r||r!==r)&&(r=s),r<0)?null:this.at(n>=0?n:r,t)}intersectsBox(e){return this.intersectBox(e,Er)!==null}intersectTriangle(e,t,n,r,i){Ar.subVectors(t,e),jr.subVectors(n,e),Mr.crossVectors(Ar,jr);let a=this.direction.dot(Mr),o;if(a>0){if(r)return null;o=1}else if(a<0)o=-1,a=-a;else return null;kr.subVectors(this.origin,e);let s=o*this.direction.dot(jr.crossVectors(kr,jr));if(s<0)return null;let c=o*this.direction.dot(Ar.cross(kr));if(c<0||s+c>a)return null;let l=-o*kr.dot(Mr);return l<0?null:this.at(l/a,i)}applyMatrix4(e){return this.origin.applyMatrix4(e),this.direction.transformDirection(e),this}equals(e){return e.origin.equals(this.origin)&&e.direction.equals(this.direction)}clone(){return new this.constructor().copy(this)}},Pr=class extends Tr{constructor(e){super(),this.isMeshBasicMaterial=!0,this.type=`MeshBasicMaterial`,this.color=new W(16777215),this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.specularMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Yt,this.combine=0,this.reflectivity=1,this.refractionRatio=.98,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap=`round`,this.wireframeLinejoin=`round`,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.specularMap=e.specularMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.combine=e.combine,this.reflectivity=e.reflectivity,this.refractionRatio=e.refractionRatio,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.fog=e.fog,this}},Fr=new U,Ir=new Nr,Lr=new hr,Rr=new V,zr=new V,Br=new V,Vr=new V,Hr=new V,Ur=new V,Wr=new V,Gr=new V,Kr=class extends pn{constructor(e=new Cr,t=new Pr){super(),this.isMesh=!0,this.type=`Mesh`,this.geometry=e,this.material=t,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.count=1,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),e.morphTargetInfluences!==void 0&&(this.morphTargetInfluences=e.morphTargetInfluences.slice()),e.morphTargetDictionary!==void 0&&(this.morphTargetDictionary=Object.assign({},e.morphTargetDictionary)),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}updateMorphTargets(){let e=this.geometry.morphAttributes,t=Object.keys(e);if(t.length>0){let n=e[t[0]];if(n!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let e=0,t=n.length;e<t;e++){let t=n[e].name||String(e);this.morphTargetInfluences.push(0),this.morphTargetDictionary[t]=e}}}}getVertexPosition(e,t){let n=this.geometry,r=n.attributes.position,i=n.morphAttributes.position,a=n.morphTargetsRelative;t.fromBufferAttribute(r,e);let o=this.morphTargetInfluences;if(i&&o){Ur.set(0,0,0);for(let n=0,r=i.length;n<r;n++){let r=o[n],s=i[n];r!==0&&(Hr.fromBufferAttribute(s,e),a?Ur.addScaledVector(Hr,r):Ur.addScaledVector(Hr.sub(t),r))}t.add(Ur)}return t}raycast(e,t){let n=this.geometry,r=this.material,i=this.matrixWorld;r!==void 0&&(n.boundingSphere===null&&n.computeBoundingSphere(),Lr.copy(n.boundingSphere),Lr.applyMatrix4(i),Ir.copy(e.ray).recast(e.near),!(Lr.containsPoint(Ir.origin)===!1&&(Ir.intersectSphere(Lr,Rr)===null||Ir.origin.distanceToSquared(Rr)>(e.far-e.near)**2))&&(Fr.copy(i).invert(),Ir.copy(e.ray).applyMatrix4(Fr),!(n.boundingBox!==null&&Ir.intersectsBox(n.boundingBox)===!1)&&this._computeIntersections(e,t,Ir)))}_computeIntersections(e,t,n){let r,i=this.geometry,a=this.material,o=i.index,s=i.attributes.position,c=i.attributes.uv,l=i.attributes.uv1,u=i.attributes.normal,d=i.groups,f=i.drawRange;if(o!==null)if(Array.isArray(a))for(let i=0,s=d.length;i<s;i++){let s=d[i],p=a[s.materialIndex],m=Math.max(s.start,f.start),h=Math.min(o.count,Math.min(s.start+s.count,f.start+f.count));for(let i=m,a=h;i<a;i+=3){let a=o.getX(i),d=o.getX(i+1),f=o.getX(i+2);r=Jr(this,p,e,n,c,l,u,a,d,f),r&&(r.faceIndex=Math.floor(i/3),r.face.materialIndex=s.materialIndex,t.push(r))}}else{let i=Math.max(0,f.start),s=Math.min(o.count,f.start+f.count);for(let d=i,f=s;d<f;d+=3){let i=o.getX(d),s=o.getX(d+1),f=o.getX(d+2);r=Jr(this,a,e,n,c,l,u,i,s,f),r&&(r.faceIndex=Math.floor(d/3),t.push(r))}}else if(s!==void 0)if(Array.isArray(a))for(let i=0,o=d.length;i<o;i++){let o=d[i],p=a[o.materialIndex],m=Math.max(o.start,f.start),h=Math.min(s.count,Math.min(o.start+o.count,f.start+f.count));for(let i=m,a=h;i<a;i+=3){let a=i,s=i+1,d=i+2;r=Jr(this,p,e,n,c,l,u,a,s,d),r&&(r.faceIndex=Math.floor(i/3),r.face.materialIndex=o.materialIndex,t.push(r))}}else{let i=Math.max(0,f.start),o=Math.min(s.count,f.start+f.count);for(let s=i,d=o;s<d;s+=3){let i=s,o=s+1,d=s+2;r=Jr(this,a,e,n,c,l,u,i,o,d),r&&(r.faceIndex=Math.floor(s/3),t.push(r))}}}};function qr(e,t,n,r,i,a,o,s){let c;if(c=t.side===1?r.intersectTriangle(o,a,i,!0,s):r.intersectTriangle(i,a,o,t.side===0,s),c===null)return null;Gr.copy(s),Gr.applyMatrix4(e.matrixWorld);let l=n.ray.origin.distanceTo(Gr);return l<n.near||l>n.far?null:{distance:l,point:Gr.clone(),object:e}}function Jr(e,t,n,r,i,a,o,s,c,l){e.getVertexPosition(s,zr),e.getVertexPosition(c,Br),e.getVertexPosition(l,Vr);let u=qr(e,t,n,r,zr,Br,Vr,Wr);if(u){let e=new V;Rn.getBarycoord(Wr,zr,Br,Vr,e),i&&(u.uv=Rn.getInterpolatedAttribute(i,s,c,l,e,new B)),a&&(u.uv1=Rn.getInterpolatedAttribute(a,s,c,l,e,new B)),o&&(u.normal=Rn.getInterpolatedAttribute(o,s,c,l,e,new V),u.normal.dot(r.direction)>0&&u.normal.multiplyScalar(-1));let t={a:s,b:c,c:l,normal:new V,materialIndex:0};Rn.getNormal(zr,Br,Vr,t.normal),u.face=t,u.barycoord=e}return u}var Yr=class extends Pt{constructor(e=null,t=1,n=1,r,i,a,o,s,l=c,u=c,d,f){super(null,a,o,s,l,u,r,i,d,f),this.isDataTexture=!0,this.image={data:e,width:t,height:n},this.generateMipmaps=!1,this.flipY=!1,this.unpackAlignment=1}},Xr=new V,Zr=new V,Qr=new H,$r=class{constructor(e=new V(1,0,0),t=0){this.isPlane=!0,this.normal=e,this.constant=t}set(e,t){return this.normal.copy(e),this.constant=t,this}setComponents(e,t,n,r){return this.normal.set(e,t,n),this.constant=r,this}setFromNormalAndCoplanarPoint(e,t){return this.normal.copy(e),this.constant=-t.dot(this.normal),this}setFromCoplanarPoints(e,t,n){let r=Xr.subVectors(n,t).cross(Zr.subVectors(e,t)).normalize();return this.setFromNormalAndCoplanarPoint(r,e),this}copy(e){return this.normal.copy(e.normal),this.constant=e.constant,this}normalize(){let e=1/this.normal.length();return this.normal.multiplyScalar(e),this.constant*=e,this}negate(){return this.constant*=-1,this.normal.negate(),this}distanceToPoint(e){return this.normal.dot(e)+this.constant}distanceToSphere(e){return this.distanceToPoint(e.center)-e.radius}projectPoint(e,t){return t.copy(e).addScaledVector(this.normal,-this.distanceToPoint(e))}intersectLine(e,t,n=!0){let r=e.delta(Xr),i=this.normal.dot(r);if(i===0)return this.distanceToPoint(e.start)===0?t.copy(e.start):null;let a=-(e.start.dot(this.normal)+this.constant)/i;return n===!0&&(a<0||a>1)?null:t.copy(e.start).addScaledVector(r,a)}intersectsLine(e){let t=this.distanceToPoint(e.start),n=this.distanceToPoint(e.end);return t<0&&n>0||n<0&&t>0}intersectsBox(e){return e.intersectsPlane(this)}intersectsSphere(e){return e.intersectsPlane(this)}coplanarPoint(e){return e.copy(this.normal).multiplyScalar(-this.constant)}applyMatrix4(e,t){let n=t||Qr.getNormalMatrix(e),r=this.coplanarPoint(Xr).applyMatrix4(e),i=this.normal.applyMatrix3(n).normalize();return this.constant=-r.dot(i),this}translate(e){return this.constant-=e.dot(this.normal),this}equals(e){return e.normal.equals(this.normal)&&e.constant===this.constant}clone(){return new this.constructor().copy(this)}},ei=new hr,ti=new B(.5,.5),ni=new V,ri=class{constructor(e=new $r,t=new $r,n=new $r,r=new $r,i=new $r,a=new $r){this.planes=[e,t,n,r,i,a]}set(e,t,n,r,i,a){let o=this.planes;return o[0].copy(e),o[1].copy(t),o[2].copy(n),o[3].copy(r),o[4].copy(i),o[5].copy(a),this}copy(e){let t=this.planes;for(let n=0;n<6;n++)t[n].copy(e.planes[n]);return this}setFromProjectionMatrix(e,t=Xe,n=!1){let r=this.planes,i=e.elements,a=i[0],o=i[1],s=i[2],c=i[3],l=i[4],u=i[5],d=i[6],f=i[7],p=i[8],m=i[9],h=i[10],g=i[11],_=i[12],v=i[13],y=i[14],b=i[15];if(r[0].setComponents(c-a,f-l,g-p,b-_).normalize(),r[1].setComponents(c+a,f+l,g+p,b+_).normalize(),r[2].setComponents(c+o,f+u,g+m,b+v).normalize(),r[3].setComponents(c-o,f-u,g-m,b-v).normalize(),n)r[4].setComponents(s,d,h,y).normalize(),r[5].setComponents(c-s,f-d,g-h,b-y).normalize();else if(r[4].setComponents(c-s,f-d,g-h,b-y).normalize(),t===2e3)r[5].setComponents(c+s,f+d,g+h,b+y).normalize();else if(t===2001)r[5].setComponents(s,d,h,y).normalize();else throw Error(`THREE.Frustum.setFromProjectionMatrix(): Invalid coordinate system: `+t);return this}intersectsObject(e){if(e.boundingSphere!==void 0)e.boundingSphere===null&&e.computeBoundingSphere(),ei.copy(e.boundingSphere).applyMatrix4(e.matrixWorld);else{let t=e.geometry;t.boundingSphere===null&&t.computeBoundingSphere(),ei.copy(t.boundingSphere).applyMatrix4(e.matrixWorld)}return this.intersectsSphere(ei)}intersectsSprite(e){return ei.center.set(0,0,0),ei.radius=.7071067811865476+ti.distanceTo(e.center),ei.applyMatrix4(e.matrixWorld),this.intersectsSphere(ei)}intersectsSphere(e){let t=this.planes,n=e.center,r=-e.radius;for(let e=0;e<6;e++)if(t[e].distanceToPoint(n)<r)return!1;return!0}intersectsBox(e){let t=this.planes;for(let n=0;n<6;n++){let r=t[n];if(ni.x=r.normal.x>0?e.max.x:e.min.x,ni.y=r.normal.y>0?e.max.y:e.min.y,ni.z=r.normal.z>0?e.max.z:e.min.z,r.distanceToPoint(ni)<0)return!1}return!0}containsPoint(e){let t=this.planes;for(let n=0;n<6;n++)if(t[n].distanceToPoint(e)<0)return!1;return!0}clone(){return new this.constructor().copy(this)}},ii=class extends Tr{constructor(e){super(),this.isLineBasicMaterial=!0,this.type=`LineBasicMaterial`,this.color=new W(16777215),this.map=null,this.linewidth=1,this.linecap=`round`,this.linejoin=`round`,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.color.copy(e.color),this.map=e.map,this.linewidth=e.linewidth,this.linecap=e.linecap,this.linejoin=e.linejoin,this.fog=e.fog,this}},ai=new V,oi=new V,si=new U,ci=new Nr,li=new hr,ui=new V,di=new V,fi=class extends pn{constructor(e=new Cr,t=new ii){super(),this.isLine=!0,this.type=`Line`,this.geometry=e,this.material=t,this.morphTargetDictionary=void 0,this.morphTargetInfluences=void 0,this.updateMorphTargets()}copy(e,t){return super.copy(e,t),this.material=Array.isArray(e.material)?e.material.slice():e.material,this.geometry=e.geometry,this}computeLineDistances(){let e=this.geometry;if(e.index===null){let t=e.attributes.position,n=[0];for(let e=1,r=t.count;e<r;e++)ai.fromBufferAttribute(t,e-1),oi.fromBufferAttribute(t,e),n[e]=n[e-1],n[e]+=ai.distanceTo(oi);e.setAttribute(`lineDistance`,new dr(n,1))}else L(`Line.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.`);return this}raycast(e,t){let n=this.geometry,r=this.matrixWorld,i=e.params.Line.threshold,a=n.drawRange;if(n.boundingSphere===null&&n.computeBoundingSphere(),li.copy(n.boundingSphere),li.applyMatrix4(r),li.radius+=i,e.ray.intersectsSphere(li)===!1)return;si.copy(r).invert(),ci.copy(e.ray).applyMatrix4(si);let o=i/((this.scale.x+this.scale.y+this.scale.z)/3),s=o*o,c=this.isLineSegments?2:1,l=n.index,u=n.attributes.position;if(l!==null){let n=Math.max(0,a.start),r=Math.min(l.count,a.start+a.count);for(let i=n,a=r-1;i<a;i+=c){let n=l.getX(i),r=l.getX(i+1),a=pi(this,e,ci,s,n,r,i);a&&t.push(a)}if(this.isLineLoop){let i=l.getX(r-1),a=l.getX(n),o=pi(this,e,ci,s,i,a,r-1);o&&t.push(o)}}else{let n=Math.max(0,a.start),r=Math.min(u.count,a.start+a.count);for(let i=n,a=r-1;i<a;i+=c){let n=pi(this,e,ci,s,i,i+1,i);n&&t.push(n)}if(this.isLineLoop){let i=pi(this,e,ci,s,r-1,n,r-1);i&&t.push(i)}}}updateMorphTargets(){let e=this.geometry.morphAttributes,t=Object.keys(e);if(t.length>0){let n=e[t[0]];if(n!==void 0){this.morphTargetInfluences=[],this.morphTargetDictionary={};for(let e=0,t=n.length;e<t;e++){let t=n[e].name||String(e);this.morphTargetInfluences.push(0),this.morphTargetDictionary[t]=e}}}}};function pi(e,t,n,r,i,a,o){let s=e.geometry.attributes.position;if(ai.fromBufferAttribute(s,i),oi.fromBufferAttribute(s,a),n.distanceSqToSegment(ai,oi,ui,di)>r)return;ui.applyMatrix4(e.matrixWorld);let c=t.ray.origin.distanceTo(ui);if(!(c<t.near||c>t.far))return{distance:c,point:di.clone().applyMatrix4(e.matrixWorld),index:o,face:null,faceIndex:null,barycoord:null,object:e}}var mi=new V,hi=new V,gi=class extends fi{constructor(e,t){super(e,t),this.isLineSegments=!0,this.type=`LineSegments`}computeLineDistances(){let e=this.geometry;if(e.index===null){let t=e.attributes.position,n=[];for(let e=0,r=t.count;e<r;e+=2)mi.fromBufferAttribute(t,e),hi.fromBufferAttribute(t,e+1),n[e]=e===0?0:n[e-1],n[e+1]=n[e]+mi.distanceTo(hi);e.setAttribute(`lineDistance`,new dr(n,1))}else L(`LineSegments.computeLineDistances(): Computation only possible with non-indexed BufferGeometry.`);return this}},_i=class extends Pt{constructor(e=[],t=301,n,r,i,a,o,s,c,l){super(e,t,n,r,i,a,o,s,c,l),this.isCubeTexture=!0,this.flipY=!1}get images(){return this.image}set images(e){this.image=e}},vi=class extends Pt{constructor(e,t,n=y,r,i,a,o=c,s=c,l,u=A,d=1){if(u!==1026&&u!==1027)throw Error(`THREE.DepthTexture: format must be either THREE.DepthFormat or THREE.DepthStencilFormat`);super({width:e,height:t,depth:d},r,i,a,o,s,u,n,l),this.isDepthTexture=!0,this.flipY=!1,this.generateMipmaps=!1,this.compareFunction=null}copy(e){return super.copy(e),this.source=new At(Object.assign({},e.image)),this.compareFunction=e.compareFunction,this}toJSON(e){let t=super.toJSON(e);return this.compareFunction!==null&&(t.compareFunction=this.compareFunction),t}},yi=class extends vi{constructor(e,t=y,n=301,r,i,a=c,o=c,s,l=A){let u={width:e,height:e,depth:1},d=[u,u,u,u,u,u];super(e,e,t,n,r,i,a,o,s,l),this.image=d,this.isCubeDepthTexture=!0,this.isCubeTexture=!0}get images(){return this.image}set images(e){this.image=e}},bi=class extends Pt{constructor(e=null){super(),this.sourceTexture=e,this.isExternalTexture=!0}copy(e){return super.copy(e),this.sourceTexture=e.sourceTexture,this}},xi=class e extends Cr{constructor(e=1,t=1,n=1,r=1,i=1,a=1){super(),this.type=`BoxGeometry`,this.parameters={width:e,height:t,depth:n,widthSegments:r,heightSegments:i,depthSegments:a};let o=this;r=Math.floor(r),i=Math.floor(i),a=Math.floor(a);let s=[],c=[],l=[],u=[],d=0,f=0;p(`z`,`y`,`x`,-1,-1,n,t,e,a,i,0),p(`z`,`y`,`x`,1,-1,n,t,-e,a,i,1),p(`x`,`z`,`y`,1,1,e,n,t,r,a,2),p(`x`,`z`,`y`,1,-1,e,n,-t,r,a,3),p(`x`,`y`,`z`,1,-1,e,t,n,r,i,4),p(`x`,`y`,`z`,-1,-1,e,t,-n,r,i,5),this.setIndex(s),this.setAttribute(`position`,new dr(c,3)),this.setAttribute(`normal`,new dr(l,3)),this.setAttribute(`uv`,new dr(u,2));function p(e,t,n,r,i,a,p,m,h,g,_){let v=a/h,y=p/g,b=a/2,x=p/2,S=m/2,C=h+1,w=g+1,T=0,E=0,D=new V;for(let a=0;a<w;a++){let o=a*y-x;for(let s=0;s<C;s++)D[e]=(s*v-b)*r,D[t]=o*i,D[n]=S,c.push(D.x,D.y,D.z),D[e]=0,D[t]=0,D[n]=m>0?1:-1,l.push(D.x,D.y,D.z),u.push(s/h),u.push(1-a/g),T+=1}for(let e=0;e<g;e++)for(let t=0;t<h;t++){let n=d+t+C*e,r=d+t+C*(e+1),i=d+(t+1)+C*(e+1),a=d+(t+1)+C*e;s.push(n,r,a),s.push(r,i,a),E+=6}o.addGroup(f,E,_),f+=E,d+=T}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(t){return new e(t.width,t.height,t.depth,t.widthSegments,t.heightSegments,t.depthSegments)}},Si=new V,Ci=new V,wi=new V,Ti=new Rn,Ei=class extends Cr{constructor(e=null,t=1){if(super(),this.type=`EdgesGeometry`,this.parameters={geometry:e,thresholdAngle:t},e!==null){let n=10**4,r=Math.cos(ut*t),i=e.getIndex(),a=e.getAttribute(`position`),o=i?i.count:a.count,s=[0,0,0],c=[`a`,`b`,`c`],l=[,,,],u={},d=[];for(let e=0;e<o;e+=3){i?(s[0]=i.getX(e),s[1]=i.getX(e+1),s[2]=i.getX(e+2)):(s[0]=e,s[1]=e+1,s[2]=e+2);let{a:t,b:o,c:f}=Ti;if(t.fromBufferAttribute(a,s[0]),o.fromBufferAttribute(a,s[1]),f.fromBufferAttribute(a,s[2]),Ti.getNormal(wi),l[0]=`${Math.round(t.x*n)},${Math.round(t.y*n)},${Math.round(t.z*n)}`,l[1]=`${Math.round(o.x*n)},${Math.round(o.y*n)},${Math.round(o.z*n)}`,l[2]=`${Math.round(f.x*n)},${Math.round(f.y*n)},${Math.round(f.z*n)}`,!(l[0]===l[1]||l[1]===l[2]||l[2]===l[0]))for(let e=0;e<3;e++){let t=(e+1)%3,n=l[e],i=l[t],a=Ti[c[e]],o=Ti[c[t]],f=`${n}_${i}`,p=`${i}_${n}`;p in u&&u[p]?(wi.dot(u[p].normal)<=r&&(d.push(a.x,a.y,a.z),d.push(o.x,o.y,o.z)),u[p]=null):f in u||(u[f]={index0:s[e],index1:s[t],normal:wi.clone()})}}for(let e in u)if(u[e]){let{index0:t,index1:n}=u[e];Si.fromBufferAttribute(a,t),Ci.fromBufferAttribute(a,n),d.push(Si.x,Si.y,Si.z),d.push(Ci.x,Ci.y,Ci.z)}this.setAttribute(`position`,new dr(d,3))}}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}};function Di(e,t,n=2){let r=t&&t.length,i=r?t[0]*n:e.length,a=Oi(e,0,i,n,!0),o=[];if(!a||a.next===a.prev)return o;let s,c,l;if(r&&(a=Fi(e,t,a,n)),e.length>80*n){s=e[0],c=e[1];let t=s,r=c;for(let a=n;a<i;a+=n){let n=e[a],i=e[a+1];n<s&&(s=n),i<c&&(c=i),n>t&&(t=n),i>r&&(r=i)}l=Math.max(t-s,r-c),l=l===0?0:32767/l}return Ai(a,o,n,s,c,l,0),o}function Oi(e,t,n,r,i){let a;if(i===aa(e,t,n,r)>0)for(let i=t;i<n;i+=r)a=na(i/r|0,e[i],e[i+1],a);else for(let i=n-r;i>=t;i-=r)a=na(i/r|0,e[i],e[i+1],a);return a&&Ji(a,a.next)&&(ra(a),a=a.next),a}function ki(e,t){if(!e)return e;t||=e;let n=e,r;do if(r=!1,!n.steiner&&(Ji(n,n.next)||qi(n.prev,n,n.next)===0)){if(ra(n),n=t=n.prev,n===n.next)break;r=!0}else n=n.next;while(r||n!==t);return t}function Ai(e,t,n,r,i,a,o){if(!e)return;!o&&a&&Bi(e,r,i,a);let s=e;for(;e.prev!==e.next;){let c=e.prev,l=e.next;if(a?Mi(e,r,i,a):ji(e)){t.push(c.i,e.i,l.i),ra(e),e=l.next,s=l.next;continue}if(e=l,e===s){o?o===1?(e=Ni(ki(e),t),Ai(e,t,n,r,i,a,2)):o===2&&Pi(e,t,n,r,i,a):Ai(ki(e),t,n,r,i,a,1);break}}}function ji(e){let t=e.prev,n=e,r=e.next;if(qi(t,n,r)>=0)return!1;let i=t.x,a=n.x,o=r.x,s=t.y,c=n.y,l=r.y,u=Math.min(i,a,o),d=Math.min(s,c,l),f=Math.max(i,a,o),p=Math.max(s,c,l),m=r.next;for(;m!==t;){if(m.x>=u&&m.x<=f&&m.y>=d&&m.y<=p&&Gi(i,s,a,c,o,l,m.x,m.y)&&qi(m.prev,m,m.next)>=0)return!1;m=m.next}return!0}function Mi(e,t,n,r){let i=e.prev,a=e,o=e.next;if(qi(i,a,o)>=0)return!1;let s=i.x,c=a.x,l=o.x,u=i.y,d=a.y,f=o.y,p=Math.min(s,c,l),m=Math.min(u,d,f),h=Math.max(s,c,l),g=Math.max(u,d,f),_=Hi(p,m,t,n,r),v=Hi(h,g,t,n,r),y=e.prevZ,b=e.nextZ;for(;y&&y.z>=_&&b&&b.z<=v;){if(y.x>=p&&y.x<=h&&y.y>=m&&y.y<=g&&y!==i&&y!==o&&Gi(s,u,c,d,l,f,y.x,y.y)&&qi(y.prev,y,y.next)>=0||(y=y.prevZ,b.x>=p&&b.x<=h&&b.y>=m&&b.y<=g&&b!==i&&b!==o&&Gi(s,u,c,d,l,f,b.x,b.y)&&qi(b.prev,b,b.next)>=0))return!1;b=b.nextZ}for(;y&&y.z>=_;){if(y.x>=p&&y.x<=h&&y.y>=m&&y.y<=g&&y!==i&&y!==o&&Gi(s,u,c,d,l,f,y.x,y.y)&&qi(y.prev,y,y.next)>=0)return!1;y=y.prevZ}for(;b&&b.z<=v;){if(b.x>=p&&b.x<=h&&b.y>=m&&b.y<=g&&b!==i&&b!==o&&Gi(s,u,c,d,l,f,b.x,b.y)&&qi(b.prev,b,b.next)>=0)return!1;b=b.nextZ}return!0}function Ni(e,t){let n=e;do{let r=n.prev,i=n.next.next;!Ji(r,i)&&Yi(r,n,n.next,i)&&$i(r,i)&&$i(i,r)&&(t.push(r.i,n.i,i.i),ra(n),ra(n.next),n=e=i),n=n.next}while(n!==e);return ki(n)}function Pi(e,t,n,r,i,a){let o=e;do{let e=o.next.next;for(;e!==o.prev;){if(o.i!==e.i&&Ki(o,e)){let s=ta(o,e);o=ki(o,o.next),s=ki(s,s.next),Ai(o,t,n,r,i,a,0),Ai(s,t,n,r,i,a,0);return}e=e.next}o=o.next}while(o!==e)}function Fi(e,t,n,r){let i=[];for(let n=0,a=t.length;n<a;n++){let o=Oi(e,t[n]*r,n<a-1?t[n+1]*r:e.length,r,!1);o===o.next&&(o.steiner=!0),i.push(Ui(o))}i.sort(Ii);for(let e=0;e<i.length;e++)n=Li(i[e],n);return n}function Ii(e,t){let n=e.x-t.x;return n===0&&(n=e.y-t.y,n===0&&(n=(e.next.y-e.y)/(e.next.x-e.x)-(t.next.y-t.y)/(t.next.x-t.x))),n}function Li(e,t){let n=Ri(e,t);if(!n)return t;let r=ta(n,e);return ki(r,r.next),ki(n,n.next)}function Ri(e,t){let n=t,r=e.x,i=e.y,a=-1/0,o;if(Ji(e,n))return n;do{if(Ji(e,n.next))return n.next;if(i<=n.y&&i>=n.next.y&&n.next.y!==n.y){let e=n.x+(i-n.y)*(n.next.x-n.x)/(n.next.y-n.y);if(e<=r&&e>a&&(a=e,o=n.x<n.next.x?n:n.next,e===r))return o}n=n.next}while(n!==t);if(!o)return null;let s=o,c=o.x,l=o.y,u=1/0;n=o;do{if(r>=n.x&&n.x>=c&&r!==n.x&&Wi(i<l?r:a,i,c,l,i<l?a:r,i,n.x,n.y)){let t=Math.abs(i-n.y)/(r-n.x);$i(n,e)&&(t<u||t===u&&(n.x>o.x||n.x===o.x&&zi(o,n)))&&(o=n,u=t)}n=n.next}while(n!==s);return o}function zi(e,t){return qi(e.prev,e,t.prev)<0&&qi(t.next,e,e.next)<0}function Bi(e,t,n,r){let i=e;do i.z===0&&(i.z=Hi(i.x,i.y,t,n,r)),i.prevZ=i.prev,i.nextZ=i.next,i=i.next;while(i!==e);i.prevZ.nextZ=null,i.prevZ=null,Vi(i)}function Vi(e){let t,n=1;do{let r=e,i;e=null;let a=null;for(t=0;r;){t++;let o=r,s=0;for(let e=0;e<n&&(s++,o=o.nextZ,o);e++);let c=n;for(;s>0||c>0&&o;)s!==0&&(c===0||!o||r.z<=o.z)?(i=r,r=r.nextZ,s--):(i=o,o=o.nextZ,c--),a?a.nextZ=i:e=i,i.prevZ=a,a=i;r=o}a.nextZ=null,n*=2}while(t>1);return e}function Hi(e,t,n,r,i){return e=(e-n)*i|0,t=(t-r)*i|0,e=(e|e<<8)&16711935,e=(e|e<<4)&252645135,e=(e|e<<2)&858993459,e=(e|e<<1)&1431655765,t=(t|t<<8)&16711935,t=(t|t<<4)&252645135,t=(t|t<<2)&858993459,t=(t|t<<1)&1431655765,e|t<<1}function Ui(e){let t=e,n=e;do(t.x<n.x||t.x===n.x&&t.y<n.y)&&(n=t),t=t.next;while(t!==e);return n}function Wi(e,t,n,r,i,a,o,s){return(i-o)*(t-s)>=(e-o)*(a-s)&&(e-o)*(r-s)>=(n-o)*(t-s)&&(n-o)*(a-s)>=(i-o)*(r-s)}function Gi(e,t,n,r,i,a,o,s){return!(e===o&&t===s)&&Wi(e,t,n,r,i,a,o,s)}function Ki(e,t){return e.next.i!==t.i&&e.prev.i!==t.i&&!Qi(e,t)&&($i(e,t)&&$i(t,e)&&ea(e,t)&&(qi(e.prev,e,t.prev)||qi(e,t.prev,t))||Ji(e,t)&&qi(e.prev,e,e.next)>0&&qi(t.prev,t,t.next)>0)}function qi(e,t,n){return(t.y-e.y)*(n.x-t.x)-(t.x-e.x)*(n.y-t.y)}function Ji(e,t){return e.x===t.x&&e.y===t.y}function Yi(e,t,n,r){let i=Zi(qi(e,t,n)),a=Zi(qi(e,t,r)),o=Zi(qi(n,r,e)),s=Zi(qi(n,r,t));return!!(i!==a&&o!==s||i===0&&Xi(e,n,t)||a===0&&Xi(e,r,t)||o===0&&Xi(n,e,r)||s===0&&Xi(n,t,r))}function Xi(e,t,n){return t.x<=Math.max(e.x,n.x)&&t.x>=Math.min(e.x,n.x)&&t.y<=Math.max(e.y,n.y)&&t.y>=Math.min(e.y,n.y)}function Zi(e){return e>0?1:e<0?-1:0}function Qi(e,t){let n=e;do{if(n.i!==e.i&&n.next.i!==e.i&&n.i!==t.i&&n.next.i!==t.i&&Yi(n,n.next,e,t))return!0;n=n.next}while(n!==e);return!1}function $i(e,t){return qi(e.prev,e,e.next)<0?qi(e,t,e.next)>=0&&qi(e,e.prev,t)>=0:qi(e,t,e.prev)<0||qi(e,e.next,t)<0}function ea(e,t){let n=e,r=!1,i=(e.x+t.x)/2,a=(e.y+t.y)/2;do n.y>a!=n.next.y>a&&n.next.y!==n.y&&i<(n.next.x-n.x)*(a-n.y)/(n.next.y-n.y)+n.x&&(r=!r),n=n.next;while(n!==e);return r}function ta(e,t){let n=ia(e.i,e.x,e.y),r=ia(t.i,t.x,t.y),i=e.next,a=t.prev;return e.next=t,t.prev=e,n.next=i,i.prev=n,r.next=n,n.prev=r,a.next=r,r.prev=a,r}function na(e,t,n,r){let i=ia(e,t,n);return r?(i.next=r.next,i.prev=r,r.next.prev=i,r.next=i):(i.prev=i,i.next=i),i}function ra(e){e.next.prev=e.prev,e.prev.next=e.next,e.prevZ&&(e.prevZ.nextZ=e.nextZ),e.nextZ&&(e.nextZ.prevZ=e.prevZ)}function ia(e,t,n){return{i:e,x:t,y:n,prev:null,next:null,z:0,prevZ:null,nextZ:null,steiner:!1}}function aa(e,t,n,r){let i=0;for(let a=t,o=n-r;a<n;a+=r)i+=(e[o]-e[a])*(e[a+1]+e[o+1]),o=a;return i}var oa=class{static triangulate(e,t,n=2){return Di(e,t,n)}},sa=class e{static area(e){let t=e.length,n=0;for(let r=t-1,i=0;i<t;r=i++)n+=e[r].x*e[i].y-e[i].x*e[r].y;return n*.5}static isClockWise(t){return e.area(t)<0}static triangulateShape(e,t){let n=[],r=[],i=[];ca(e),la(n,e);let a=e.length;t.forEach(ca);for(let e=0;e<t.length;e++)r.push(a),a+=t[e].length,la(n,t[e]);let o=oa.triangulate(n,r);for(let e=0;e<o.length;e+=3)i.push(o.slice(e,e+3));return i}};function ca(e){let t=e.length;t>2&&e[t-1].equals(e[0])&&e.pop()}function la(e,t){for(let n=0;n<t.length;n++)e.push(t[n].x),e.push(t[n].y)}var ua=class e extends Cr{constructor(e=1,t=1,n=1,r=1){super(),this.type=`PlaneGeometry`,this.parameters={width:e,height:t,widthSegments:n,heightSegments:r};let i=e/2,a=t/2,o=Math.floor(n),s=Math.floor(r),c=o+1,l=s+1,u=e/o,d=t/s,f=[],p=[],m=[],h=[];for(let e=0;e<l;e++){let t=e*d-a;for(let n=0;n<c;n++){let r=n*u-i;p.push(r,-t,0),m.push(0,0,1),h.push(n/o),h.push(1-e/s)}}for(let e=0;e<s;e++)for(let t=0;t<o;t++){let n=t+c*e,r=t+c*(e+1),i=t+1+c*(e+1),a=t+1+c*e;f.push(n,r,a),f.push(r,i,a)}this.setIndex(f),this.setAttribute(`position`,new dr(p,3)),this.setAttribute(`normal`,new dr(m,3)),this.setAttribute(`uv`,new dr(h,2))}copy(e){return super.copy(e),this.parameters=Object.assign({},e.parameters),this}static fromJSON(t){return new e(t.width,t.height,t.widthSegments,t.heightSegments)}};function da(e){let t={};for(let n in e){t[n]={};for(let r in e[n]){let i=e[n][r];if(pa(i))i.isRenderTargetTexture?(L(`UniformsUtils: Textures of render targets cannot be cloned via cloneUniforms() or mergeUniforms().`),t[n][r]=null):t[n][r]=i.clone();else if(Array.isArray(i))if(pa(i[0])){let e=[];for(let t=0,n=i.length;t<n;t++)e[t]=i[t].clone();t[n][r]=e}else t[n][r]=i.slice();else t[n][r]=i}}return t}function fa(e){let t={};for(let n=0;n<e.length;n++){let r=da(e[n]);for(let e in r)t[e]=r[e]}return t}function pa(e){return e&&(e.isColor||e.isMatrix3||e.isMatrix4||e.isVector2||e.isVector3||e.isVector4||e.isTexture||e.isQuaternion)}function ma(e){let t=[];for(let n=0;n<e.length;n++)t.push(e[n].clone());return t}function ha(e){let t=e.getRenderTarget();return t===null?e.outputColorSpace:t.isXRRenderTarget===!0?t.texture.colorSpace:wt.workingColorSpace}var ga={clone:da,merge:fa},_a=`void main() {
	gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 );
}`,va=`void main() {
	gl_FragColor = vec4( 1.0, 0.0, 0.0, 1.0 );
}`,ya=class extends Tr{constructor(e){super(),this.isShaderMaterial=!0,this.type=`ShaderMaterial`,this.defines={},this.uniforms={},this.uniformsGroups=[],this.vertexShader=_a,this.fragmentShader=va,this.linewidth=1,this.wireframe=!1,this.wireframeLinewidth=1,this.fog=!1,this.lights=!1,this.clipping=!1,this.forceSinglePass=!0,this.extensions={clipCullDistance:!1,multiDraw:!1},this.defaultAttributeValues={color:[1,1,1],uv:[0,0],uv1:[0,0]},this.index0AttributeName=void 0,this.uniformsNeedUpdate=!1,this.glslVersion=null,e!==void 0&&this.setValues(e)}copy(e){return super.copy(e),this.fragmentShader=e.fragmentShader,this.vertexShader=e.vertexShader,this.uniforms=da(e.uniforms),this.uniformsGroups=ma(e.uniformsGroups),this.defines=Object.assign({},e.defines),this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.fog=e.fog,this.lights=e.lights,this.clipping=e.clipping,this.extensions=Object.assign({},e.extensions),this.glslVersion=e.glslVersion,this.defaultAttributeValues=Object.assign({},e.defaultAttributeValues),this.index0AttributeName=e.index0AttributeName,this.uniformsNeedUpdate=e.uniformsNeedUpdate,this}toJSON(e){let t=super.toJSON(e);t.glslVersion=this.glslVersion,t.uniforms={};for(let n in this.uniforms){let r=this.uniforms[n].value;r&&r.isTexture?t.uniforms[n]={type:`t`,value:r.toJSON(e).uuid}:r&&r.isColor?t.uniforms[n]={type:`c`,value:r.getHex()}:r&&r.isVector2?t.uniforms[n]={type:`v2`,value:r.toArray()}:r&&r.isVector3?t.uniforms[n]={type:`v3`,value:r.toArray()}:r&&r.isVector4?t.uniforms[n]={type:`v4`,value:r.toArray()}:r&&r.isMatrix3?t.uniforms[n]={type:`m3`,value:r.toArray()}:r&&r.isMatrix4?t.uniforms[n]={type:`m4`,value:r.toArray()}:t.uniforms[n]={value:r}}Object.keys(this.defines).length>0&&(t.defines=this.defines),t.vertexShader=this.vertexShader,t.fragmentShader=this.fragmentShader,t.lights=this.lights,t.clipping=this.clipping;let n={};for(let e in this.extensions)this.extensions[e]===!0&&(n[e]=!0);return Object.keys(n).length>0&&(t.extensions=n),t}fromJSON(e,t){if(super.fromJSON(e,t),e.uniforms!==void 0)for(let n in e.uniforms){let r=e.uniforms[n];switch(this.uniforms[n]={},r.type){case`t`:this.uniforms[n].value=t[r.value]||null;break;case`c`:this.uniforms[n].value=new W().setHex(r.value);break;case`v2`:this.uniforms[n].value=new B().fromArray(r.value);break;case`v3`:this.uniforms[n].value=new V().fromArray(r.value);break;case`v4`:this.uniforms[n].value=new Ft().fromArray(r.value);break;case`m3`:this.uniforms[n].value=new H().fromArray(r.value);break;case`m4`:this.uniforms[n].value=new U().fromArray(r.value);break;default:this.uniforms[n].value=r.value}}if(e.defines!==void 0&&(this.defines=e.defines),e.vertexShader!==void 0&&(this.vertexShader=e.vertexShader),e.fragmentShader!==void 0&&(this.fragmentShader=e.fragmentShader),e.glslVersion!==void 0&&(this.glslVersion=e.glslVersion),e.extensions!==void 0)for(let t in e.extensions)this.extensions[t]=e.extensions[t];return e.lights!==void 0&&(this.lights=e.lights),e.clipping!==void 0&&(this.clipping=e.clipping),this}},ba=class extends ya{constructor(e){super(e),this.isRawShaderMaterial=!0,this.type=`RawShaderMaterial`}},xa=class extends Tr{constructor(e){super(),this.isMeshStandardMaterial=!0,this.type=`MeshStandardMaterial`,this.defines={STANDARD:``},this.color=new W(16777215),this.roughness=1,this.metalness=0,this.map=null,this.lightMap=null,this.lightMapIntensity=1,this.aoMap=null,this.aoMapIntensity=1,this.emissive=new W(0),this.emissiveIntensity=1,this.emissiveMap=null,this.bumpMap=null,this.bumpScale=1,this.normalMap=null,this.normalMapType=0,this.normalScale=new B(1,1),this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.roughnessMap=null,this.metalnessMap=null,this.alphaMap=null,this.envMap=null,this.envMapRotation=new Yt,this.envMapIntensity=1,this.wireframe=!1,this.wireframeLinewidth=1,this.wireframeLinecap=`round`,this.wireframeLinejoin=`round`,this.flatShading=!1,this.fog=!0,this.setValues(e)}copy(e){return super.copy(e),this.defines={STANDARD:``},this.color.copy(e.color),this.roughness=e.roughness,this.metalness=e.metalness,this.map=e.map,this.lightMap=e.lightMap,this.lightMapIntensity=e.lightMapIntensity,this.aoMap=e.aoMap,this.aoMapIntensity=e.aoMapIntensity,this.emissive.copy(e.emissive),this.emissiveMap=e.emissiveMap,this.emissiveIntensity=e.emissiveIntensity,this.bumpMap=e.bumpMap,this.bumpScale=e.bumpScale,this.normalMap=e.normalMap,this.normalMapType=e.normalMapType,this.normalScale.copy(e.normalScale),this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.roughnessMap=e.roughnessMap,this.metalnessMap=e.metalnessMap,this.alphaMap=e.alphaMap,this.envMap=e.envMap,this.envMapRotation.copy(e.envMapRotation),this.envMapIntensity=e.envMapIntensity,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this.wireframeLinecap=e.wireframeLinecap,this.wireframeLinejoin=e.wireframeLinejoin,this.flatShading=e.flatShading,this.fog=e.fog,this}},Sa=class extends xa{constructor(e){super(),this.isMeshPhysicalMaterial=!0,this.defines={STANDARD:``,PHYSICAL:``},this.type=`MeshPhysicalMaterial`,this.anisotropyRotation=0,this.anisotropyMap=null,this.clearcoatMap=null,this.clearcoatRoughness=0,this.clearcoatRoughnessMap=null,this.clearcoatNormalScale=new B(1,1),this.clearcoatNormalMap=null,this.ior=1.5,Object.defineProperty(this,"reflectivity",{get:function(){return z(2.5*(this.ior-1)/(this.ior+1),0,1)},set:function(e){this.ior=(1+.4*e)/(1-.4*e)}}),this.iridescenceMap=null,this.iridescenceIOR=1.3,this.iridescenceThicknessRange=[100,400],this.iridescenceThicknessMap=null,this.sheenColor=new W(0),this.sheenColorMap=null,this.sheenRoughness=1,this.sheenRoughnessMap=null,this.transmissionMap=null,this.thickness=0,this.thicknessMap=null,this.attenuationDistance=1/0,this.attenuationColor=new W(1,1,1),this.specularIntensity=1,this.specularIntensityMap=null,this.specularColor=new W(1,1,1),this.specularColorMap=null,this._anisotropy=0,this._clearcoat=0,this._dispersion=0,this._iridescence=0,this._sheen=0,this._transmission=0,this.setValues(e)}get anisotropy(){return this._anisotropy}set anisotropy(e){this._anisotropy>0!=e>0&&this.version++,this._anisotropy=e}get clearcoat(){return this._clearcoat}set clearcoat(e){this._clearcoat>0!=e>0&&this.version++,this._clearcoat=e}get iridescence(){return this._iridescence}set iridescence(e){this._iridescence>0!=e>0&&this.version++,this._iridescence=e}get dispersion(){return this._dispersion}set dispersion(e){this._dispersion>0!=e>0&&this.version++,this._dispersion=e}get sheen(){return this._sheen}set sheen(e){this._sheen>0!=e>0&&this.version++,this._sheen=e}get transmission(){return this._transmission}set transmission(e){this._transmission>0!=e>0&&this.version++,this._transmission=e}copy(e){return super.copy(e),this.defines={STANDARD:``,PHYSICAL:``},this.anisotropy=e.anisotropy,this.anisotropyRotation=e.anisotropyRotation,this.anisotropyMap=e.anisotropyMap,this.clearcoat=e.clearcoat,this.clearcoatMap=e.clearcoatMap,this.clearcoatRoughness=e.clearcoatRoughness,this.clearcoatRoughnessMap=e.clearcoatRoughnessMap,this.clearcoatNormalMap=e.clearcoatNormalMap,this.clearcoatNormalScale.copy(e.clearcoatNormalScale),this.dispersion=e.dispersion,this.ior=e.ior,this.iridescence=e.iridescence,this.iridescenceMap=e.iridescenceMap,this.iridescenceIOR=e.iridescenceIOR,this.iridescenceThicknessRange=[...e.iridescenceThicknessRange],this.iridescenceThicknessMap=e.iridescenceThicknessMap,this.sheen=e.sheen,this.sheenColor.copy(e.sheenColor),this.sheenColorMap=e.sheenColorMap,this.sheenRoughness=e.sheenRoughness,this.sheenRoughnessMap=e.sheenRoughnessMap,this.transmission=e.transmission,this.transmissionMap=e.transmissionMap,this.thickness=e.thickness,this.thicknessMap=e.thicknessMap,this.attenuationDistance=e.attenuationDistance,this.attenuationColor.copy(e.attenuationColor),this.specularIntensity=e.specularIntensity,this.specularIntensityMap=e.specularIntensityMap,this.specularColor.copy(e.specularColor),this.specularColorMap=e.specularColorMap,this}},Ca=class extends Tr{constructor(e){super(),this.isMeshDepthMaterial=!0,this.type=`MeshDepthMaterial`,this.depthPacking=Ue,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.wireframe=!1,this.wireframeLinewidth=1,this.setValues(e)}copy(e){return super.copy(e),this.depthPacking=e.depthPacking,this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this.wireframe=e.wireframe,this.wireframeLinewidth=e.wireframeLinewidth,this}},wa=class extends Tr{constructor(e){super(),this.isMeshDistanceMaterial=!0,this.type=`MeshDistanceMaterial`,this.map=null,this.alphaMap=null,this.displacementMap=null,this.displacementScale=1,this.displacementBias=0,this.setValues(e)}copy(e){return super.copy(e),this.map=e.map,this.alphaMap=e.alphaMap,this.displacementMap=e.displacementMap,this.displacementScale=e.displacementScale,this.displacementBias=e.displacementBias,this}};function Ta(e,t){return!e||e.constructor===t?e:typeof t.BYTES_PER_ELEMENT==`number`?new t(e):Array.prototype.slice.call(e)}var Ea=class{constructor(e,t,n,r){this.parameterPositions=e,this._cachedIndex=0,this.resultBuffer=r===void 0?new t.constructor(n):r,this.sampleValues=t,this.valueSize=n,this.settings=null,this.DefaultSettings_={}}evaluate(e){let t=this.parameterPositions,n=this._cachedIndex,r=t[n],i=t[n-1];validate_interval:{seek:{let a;linear_scan:{forward_scan:if(!(e<r)){for(let a=n+2;;){if(r===void 0){if(e<i)break forward_scan;return n=t.length,this._cachedIndex=n,this.copySampleValue_(n-1)}if(n===a)break;if(i=r,r=t[++n],e<r)break seek}a=t.length;break linear_scan}if(!(e>=i)){let o=t[1];e<o&&(n=2,i=o);for(let a=n-2;;){if(i===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(n===a)break;if(r=i,i=t[--n-1],e>=i)break seek}a=n,n=0;break linear_scan}break validate_interval}for(;n<a;){let r=n+a>>>1;e<t[r]?a=r:n=r+1}if(r=t[n],i=t[n-1],i===void 0)return this._cachedIndex=0,this.copySampleValue_(0);if(r===void 0)return n=t.length,this._cachedIndex=n,this.copySampleValue_(n-1)}this._cachedIndex=n,this.intervalChanged_(n,i,r)}return this.interpolate_(n,i,e,r)}getSettings_(){return this.settings||this.DefaultSettings_}copySampleValue_(e){let t=this.resultBuffer,n=this.sampleValues,r=this.valueSize,i=e*r;for(let e=0;e!==r;++e)t[e]=n[i+e];return t}interpolate_(){throw Error(`THREE.Interpolant: Call to abstract method.`)}intervalChanged_(){}},Da=class extends Ea{constructor(e,t,n,r){super(e,t,n,r),this._weightPrev=-0,this._offsetPrev=-0,this._weightNext=-0,this._offsetNext=-0,this.DefaultSettings_={endingStart:Be,endingEnd:Be}}intervalChanged_(e,t,n){let r=this.parameterPositions,i=e-2,a=e+1,o=r[i],s=r[a];if(o===void 0)switch(this.getSettings_().endingStart){case Ve:i=e,o=2*t-n;break;case He:i=r.length-2,o=t+r[i]-r[i+1];break;default:i=e,o=n}if(s===void 0)switch(this.getSettings_().endingEnd){case Ve:a=e,s=2*n-t;break;case He:a=1,s=n+r[1]-r[0];break;default:a=e-1,s=t}let c=(n-t)*.5,l=this.valueSize;this._weightPrev=c/(t-o),this._weightNext=c/(s-n),this._offsetPrev=i*l,this._offsetNext=a*l}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=this._offsetPrev,u=this._offsetNext,d=this._weightPrev,f=this._weightNext,p=(n-t)/(r-t),m=p*p,h=m*p,g=-d*h+2*d*m-d*p,_=(1+d)*h+(-1.5-2*d)*m+(-.5+d)*p+1,v=(-1-f)*h+(1.5+f)*m+.5*p,y=f*h-f*m;for(let e=0;e!==o;++e)i[e]=g*a[l+e]+_*a[c+e]+v*a[s+e]+y*a[u+e];return i}},Oa=class extends Ea{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=(n-t)/(r-t),u=1-l;for(let e=0;e!==o;++e)i[e]=a[c+e]*u+a[s+e]*l;return i}},ka=class extends Ea{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e){return this.copySampleValue_(e-1)}},Aa=class extends Ea{interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=e*o,c=s-o,l=this.inTangents,u=this.outTangents;if(!l||!u){let e=(n-t)/(r-t),l=1-e;for(let t=0;t!==o;++t)i[t]=a[c+t]*l+a[s+t]*e;return i}let d=o*2,f=e-1;for(let p=0;p!==o;++p){let o=a[c+p],m=a[s+p],h=f*d+p*2,g=u[h],_=u[h+1],v=e*d+p*2,y=l[v],b=l[v+1],x=(n-t)/(r-t),S,C,w,T,E;for(let e=0;e<8;e++){S=x*x,C=S*x,w=1-x,T=w*w,E=T*w;let e=E*t+3*T*x*g+3*w*S*y+C*r-n;if(Math.abs(e)<1e-10)break;let i=3*T*(g-t)+6*w*x*(y-g)+3*S*(r-y);if(Math.abs(i)<1e-10)break;x-=e/i,x=Math.max(0,Math.min(1,x))}i[p]=E*o+3*T*x*_+3*w*S*b+C*m}return i}},ja=class{constructor(e,t,n,r){if(e===void 0)throw Error(`THREE.KeyframeTrack: track name is undefined`);if(t===void 0||t.length===0)throw Error(`THREE.KeyframeTrack: no keyframes in track named `+e);this.name=e,this.times=Ta(t,this.TimeBufferType),this.values=Ta(n,this.ValueBufferType),this.setInterpolation(r||this.DefaultInterpolation)}static toJSON(e){let t=e.constructor,n;if(t.toJSON!==this.toJSON)n=t.toJSON(e);else{n={name:e.name,times:Ta(e.times,Array),values:Ta(e.values,Array)};let t=e.getInterpolation();t!==e.DefaultInterpolation&&(n.interpolation=t)}return n.type=e.ValueTypeName,n}InterpolantFactoryMethodDiscrete(e){return new ka(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodLinear(e){return new Oa(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodSmooth(e){return new Da(this.times,this.values,this.getValueSize(),e)}InterpolantFactoryMethodBezier(e){let t=new Aa(this.times,this.values,this.getValueSize(),e);return this.settings&&(t.inTangents=this.settings.inTangents,t.outTangents=this.settings.outTangents),t}setInterpolation(e){let t;switch(e){case F:t=this.InterpolantFactoryMethodDiscrete;break;case Re:t=this.InterpolantFactoryMethodLinear;break;case I:t=this.InterpolantFactoryMethodSmooth;break;case ze:t=this.InterpolantFactoryMethodBezier;break}if(t===void 0){let t=`unsupported interpolation for `+this.ValueTypeName+` keyframe track named `+this.name;if(this.createInterpolant===void 0)if(e!==this.DefaultInterpolation)this.setInterpolation(this.DefaultInterpolation);else throw Error(t);return L(`KeyframeTrack:`,t),this}return this.createInterpolant=t,this}getInterpolation(){switch(this.createInterpolant){case this.InterpolantFactoryMethodDiscrete:return F;case this.InterpolantFactoryMethodLinear:return Re;case this.InterpolantFactoryMethodSmooth:return I;case this.InterpolantFactoryMethodBezier:return ze}}getValueSize(){return this.values.length/this.times.length}shift(e){if(e!==0){let t=this.times;for(let n=0,r=t.length;n!==r;++n)t[n]+=e}return this}scale(e){if(e!==1){let t=this.times;for(let n=0,r=t.length;n!==r;++n)t[n]*=e}return this}trim(e,t){let n=this.times,r=n.length,i=0,a=r-1;for(;i!==r&&n[i]<e;)++i;for(;a!==-1&&n[a]>t;)--a;if(++a,i!==0||a!==r){i>=a&&(a=Math.max(a,1),i=a-1);let e=this.getValueSize();this.times=n.slice(i,a),this.values=this.values.slice(i*e,a*e)}return this}validate(){let e=!0,t=this.getValueSize();t-Math.floor(t)!==0&&(R(`KeyframeTrack: Invalid value size in track.`,this),e=!1);let n=this.times,r=this.values,i=n.length;i===0&&(R(`KeyframeTrack: Track is empty.`,this),e=!1);let a=null;for(let t=0;t!==i;t++){let r=n[t];if(typeof r==`number`&&isNaN(r)){R(`KeyframeTrack: Time is not a valid number.`,this,t,r),e=!1;break}if(a!==null&&a>r){R(`KeyframeTrack: Out of order keys.`,this,t,r,a),e=!1;break}a=r}if(r!==void 0&&Qe(r))for(let t=0,n=r.length;t!==n;++t){let n=r[t];if(isNaN(n)){R(`KeyframeTrack: Value is not a valid number.`,this,t,n),e=!1;break}}return e}optimize(){let e=this.times.slice(),t=this.values.slice(),n=this.getValueSize(),r=this.getInterpolation()===I,i=e.length-1,a=1;for(let o=1;o<i;++o){let i=!1,s=e[o];if(s!==e[o+1]&&(o!==1||s!==e[0]))if(r)i=!0;else{let e=o*n,r=e-n,a=e+n;for(let o=0;o!==n;++o){let n=t[e+o];if(n!==t[r+o]||n!==t[a+o]){i=!0;break}}}if(i){if(o!==a){e[a]=e[o];let r=o*n,i=a*n;for(let e=0;e!==n;++e)t[i+e]=t[r+e]}++a}}if(i>0){e[a]=e[i];for(let e=i*n,r=a*n,o=0;o!==n;++o)t[r+o]=t[e+o];++a}return a===e.length?(this.times=e,this.values=t):(this.times=e.slice(0,a),this.values=t.slice(0,a*n)),this}clone(){let e=this.times.slice(),t=this.values.slice(),n=this.constructor,r=new n(this.name,e,t);return r.createInterpolant=this.createInterpolant,r}};ja.prototype.ValueTypeName=``,ja.prototype.TimeBufferType=Float32Array,ja.prototype.ValueBufferType=Float32Array,ja.prototype.DefaultInterpolation=Re;var Ma=class extends ja{constructor(e,t,n){super(e,t,n)}};Ma.prototype.ValueTypeName=`bool`,Ma.prototype.ValueBufferType=Array,Ma.prototype.DefaultInterpolation=F,Ma.prototype.InterpolantFactoryMethodLinear=void 0,Ma.prototype.InterpolantFactoryMethodSmooth=void 0;var Na=class extends ja{constructor(e,t,n,r){super(e,t,n,r)}};Na.prototype.ValueTypeName=`color`;var Pa=class extends ja{constructor(e,t,n,r){super(e,t,n,r)}};Pa.prototype.ValueTypeName=`number`;var Fa=class extends Ea{constructor(e,t,n,r){super(e,t,n,r)}interpolate_(e,t,n,r){let i=this.resultBuffer,a=this.sampleValues,o=this.valueSize,s=(n-t)/(r-t),c=e*o;for(let e=c+o;c!==e;c+=4)_t.slerpFlat(i,0,a,c-o,a,c,s);return i}},Ia=class extends ja{constructor(e,t,n,r){super(e,t,n,r)}InterpolantFactoryMethodLinear(e){return new Fa(this.times,this.values,this.getValueSize(),e)}};Ia.prototype.ValueTypeName=`quaternion`,Ia.prototype.InterpolantFactoryMethodSmooth=void 0;var La=class extends ja{constructor(e,t,n){super(e,t,n)}};La.prototype.ValueTypeName=`string`,La.prototype.ValueBufferType=Array,La.prototype.DefaultInterpolation=F,La.prototype.InterpolantFactoryMethodLinear=void 0,La.prototype.InterpolantFactoryMethodSmooth=void 0;var Ra=class extends ja{constructor(e,t,n,r){super(e,t,n,r)}};Ra.prototype.ValueTypeName=`vector`;var za=new class{constructor(e,t,n){let r=this,i=!1,a=0,o=0,s,c=[];this.onStart=void 0,this.onLoad=e,this.onProgress=t,this.onError=n,this._abortController=null,this.itemStart=function(e){o++,i===!1&&r.onStart!==void 0&&r.onStart(e,a,o),i=!0},this.itemEnd=function(e){a++,r.onProgress!==void 0&&r.onProgress(e,a,o),a===o&&(i=!1,r.onLoad!==void 0&&r.onLoad())},this.itemError=function(e){r.onError!==void 0&&r.onError(e)},this.resolveURL=function(e){return e=e.normalize(`NFC`),s?s(e):e},this.setURLModifier=function(e){return s=e,this},this.addHandler=function(e,t){return c.push(e,t),this},this.removeHandler=function(e){let t=c.indexOf(e);return t!==-1&&c.splice(t,2),this},this.getHandler=function(e){for(let t=0,n=c.length;t<n;t+=2){let n=c[t],r=c[t+1];if(n.global&&(n.lastIndex=0),n.test(e))return r}return null},this.abort=function(){return this.abortController.abort(),this._abortController=null,this}}get abortController(){return this._abortController||=new AbortController,this._abortController}},Ba=class{constructor(e){this.manager=e===void 0?za:e,this.crossOrigin=`anonymous`,this.withCredentials=!1,this.path=``,this.resourcePath=``,this.requestHeader={},typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}load(){}loadAsync(e,t){let n=this;return new Promise(function(r,i){n.load(e,r,t,i)})}parse(){}setCrossOrigin(e){return this.crossOrigin=e,this}setWithCredentials(e){return this.withCredentials=e,this}setPath(e){return this.path=e,this}setResourcePath(e){return this.resourcePath=e,this}setRequestHeader(e){return this.requestHeader=e,this}abort(){return this}};Ba.DEFAULT_MATERIAL_NAME=`__DEFAULT`;var Va=class extends pn{constructor(e,t=1){super(),this.isLight=!0,this.type=`Light`,this.color=new W(e),this.intensity=t}dispose(){this.dispatchEvent({type:`dispose`})}copy(e,t){return super.copy(e,t),this.color.copy(e.color),this.intensity=e.intensity,this}toJSON(e){let t=super.toJSON(e);return t.object.color=this.color.getHex(),t.object.intensity=this.intensity,t}},Ha=new U,Ua=new V,Wa=new V,Ga=class{constructor(e){this.camera=e,this.intensity=1,this.bias=0,this.biasNode=null,this.normalBias=0,this.radius=1,this.blurSamples=8,this.mapSize=new B(512,512),this.mapType=m,this.map=null,this.mapPass=null,this.matrix=new U,this.autoUpdate=!0,this.needsUpdate=!1,this._frustum=new ri,this._frameExtents=new B(1,1),this._viewportCount=1,this._viewports=[new Ft(0,0,1,1)]}getViewportCount(){return this._viewportCount}getFrustum(){return this._frustum}updateMatrices(e){let t=this.camera,n=this.matrix;Ua.setFromMatrixPosition(e.matrixWorld),t.position.copy(Ua),Wa.setFromMatrixPosition(e.target.matrixWorld),t.lookAt(Wa),t.updateMatrixWorld(),Ha.multiplyMatrices(t.projectionMatrix,t.matrixWorldInverse),this._frustum.setFromProjectionMatrix(Ha,t.coordinateSystem,t.reversedDepth),t.coordinateSystem===2001||t.reversedDepth?n.set(.5,0,0,.5,0,.5,0,.5,0,0,1,0,0,0,0,1):n.set(.5,0,0,.5,0,.5,0,.5,0,0,.5,.5,0,0,0,1),n.multiply(Ha)}getViewport(e){return this._viewports[e]}getFrameExtents(){return this._frameExtents}dispose(){this.map&&this.map.dispose(),this.mapPass&&this.mapPass.dispose()}copy(e){return this.camera=e.camera.clone(),this.intensity=e.intensity,this.bias=e.bias,this.radius=e.radius,this.autoUpdate=e.autoUpdate,this.needsUpdate=e.needsUpdate,this.normalBias=e.normalBias,this.blurSamples=e.blurSamples,this.mapSize.copy(e.mapSize),this.biasNode=e.biasNode,this}clone(){return new this.constructor().copy(this)}toJSON(){let e={};return this.intensity!==1&&(e.intensity=this.intensity),this.bias!==0&&(e.bias=this.bias),this.normalBias!==0&&(e.normalBias=this.normalBias),this.radius!==1&&(e.radius=this.radius),(this.mapSize.x!==512||this.mapSize.y!==512)&&(e.mapSize=this.mapSize.toArray()),e.camera=this.camera.toJSON(!1).object,delete e.camera.matrix,e}},Ka=new V,qa=new _t,Ja=new V,Ya=class extends pn{constructor(){super(),this.isCamera=!0,this.type=`Camera`,this.matrixWorldInverse=new U,this.projectionMatrix=new U,this.projectionMatrixInverse=new U,this.coordinateSystem=Xe,this._reversedDepth=!1}get reversedDepth(){return this._reversedDepth}copy(e,t){return super.copy(e,t),this.matrixWorldInverse.copy(e.matrixWorldInverse),this.projectionMatrix.copy(e.projectionMatrix),this.projectionMatrixInverse.copy(e.projectionMatrixInverse),this.coordinateSystem=e.coordinateSystem,this}getWorldDirection(e){return super.getWorldDirection(e).negate()}updateMatrixWorld(e){super.updateMatrixWorld(e),this.matrixWorld.decompose(Ka,qa,Ja),Ja.x===1&&Ja.y===1&&Ja.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Ka,qa,Ja.set(1,1,1)).invert()}updateWorldMatrix(e,t,n=!1){super.updateWorldMatrix(e,t,n),this.matrixWorld.decompose(Ka,qa,Ja),Ja.x===1&&Ja.y===1&&Ja.z===1?this.matrixWorldInverse.copy(this.matrixWorld).invert():this.matrixWorldInverse.compose(Ka,qa,Ja.set(1,1,1)).invert()}clone(){return new this.constructor().copy(this)}},Xa=new V,Za=new B,Qa=new B,$a=class extends Ya{constructor(e=50,t=1,n=.1,r=2e3){super(),this.isPerspectiveCamera=!0,this.type=`PerspectiveCamera`,this.fov=e,this.zoom=1,this.near=n,this.far=r,this.focus=10,this.aspect=t,this.view=null,this.filmGauge=35,this.filmOffset=0,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.fov=e.fov,this.zoom=e.zoom,this.near=e.near,this.far=e.far,this.focus=e.focus,this.aspect=e.aspect,this.view=e.view===null?null:Object.assign({},e.view),this.filmGauge=e.filmGauge,this.filmOffset=e.filmOffset,this}setFocalLength(e){let t=.5*this.getFilmHeight()/e;this.fov=dt*2*Math.atan(t),this.updateProjectionMatrix()}getFocalLength(){let e=Math.tan(ut*.5*this.fov);return .5*this.getFilmHeight()/e}getEffectiveFOV(){return dt*2*Math.atan(Math.tan(ut*.5*this.fov)/this.zoom)}getFilmWidth(){return this.filmGauge*Math.min(this.aspect,1)}getFilmHeight(){return this.filmGauge/Math.max(this.aspect,1)}getViewBounds(e,t,n){Xa.set(-1,-1,.5).applyMatrix4(this.projectionMatrixInverse),t.set(Xa.x,Xa.y).multiplyScalar(-e/Xa.z),Xa.set(1,1,.5).applyMatrix4(this.projectionMatrixInverse),n.set(Xa.x,Xa.y).multiplyScalar(-e/Xa.z)}getViewSize(e,t){return this.getViewBounds(e,Za,Qa),t.subVectors(Qa,Za)}setViewOffset(e,t,n,r,i,a){this.aspect=e/t,this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=n,this.view.offsetY=r,this.view.width=i,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let e=this.near,t=e*Math.tan(ut*.5*this.fov)/this.zoom,n=2*t,r=this.aspect*n,i=-.5*r,a=this.view;if(this.view!==null&&this.view.enabled){let e=a.fullWidth,o=a.fullHeight;i+=a.offsetX*r/e,t-=a.offsetY*n/o,r*=a.width/e,n*=a.height/o}let o=this.filmOffset;o!==0&&(i+=e*o/this.getFilmWidth()),this.projectionMatrix.makePerspective(i,i+r,t,t-n,e,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){let t=super.toJSON(e);return t.object.fov=this.fov,t.object.zoom=this.zoom,t.object.near=this.near,t.object.far=this.far,t.object.focus=this.focus,t.object.aspect=this.aspect,this.view!==null&&(t.object.view=Object.assign({},this.view)),t.object.filmGauge=this.filmGauge,t.object.filmOffset=this.filmOffset,t}},eo=class extends Ga{constructor(){super(new $a(50,1,.5,500)),this.isSpotLightShadow=!0,this.focus=1,this.aspect=1}updateMatrices(e){let t=this.camera,n=dt*2*e.angle*this.focus,r=this.mapSize.width/this.mapSize.height*this.aspect,i=e.distance||t.far;(n!==t.fov||r!==t.aspect||i!==t.far)&&(t.fov=n,t.aspect=r,t.far=i,t.updateProjectionMatrix()),super.updateMatrices(e)}copy(e){return super.copy(e),this.focus=e.focus,this}},to=class extends Va{constructor(e,t,n=0,r=Math.PI/3,i=0,a=2){super(e,t),this.isSpotLight=!0,this.type=`SpotLight`,this.position.copy(pn.DEFAULT_UP),this.updateMatrix(),this.target=new pn,this.distance=n,this.angle=r,this.penumbra=i,this.decay=a,this.map=null,this.shadow=new eo}get power(){return this.intensity*Math.PI}set power(e){this.intensity=e/Math.PI}dispose(){super.dispose(),this.shadow.dispose()}copy(e,t){return super.copy(e,t),this.distance=e.distance,this.angle=e.angle,this.penumbra=e.penumbra,this.decay=e.decay,this.target=e.target.clone(),this.map=e.map,this.shadow=e.shadow.clone(),this}toJSON(e){let t=super.toJSON(e);return t.object.distance=this.distance,t.object.angle=this.angle,t.object.decay=this.decay,t.object.penumbra=this.penumbra,t.object.target=this.target.uuid,this.map&&this.map.isTexture&&(t.object.map=this.map.toJSON(e).uuid),t.object.shadow=this.shadow.toJSON(),t}},no=class extends Ga{constructor(){super(new $a(90,1,.5,500)),this.isPointLightShadow=!0}},ro=class extends Va{constructor(e,t,n=0,r=2){super(e,t),this.isPointLight=!0,this.type=`PointLight`,this.distance=n,this.decay=r,this.shadow=new no}get power(){return this.intensity*4*Math.PI}set power(e){this.intensity=e/(4*Math.PI)}dispose(){super.dispose(),this.shadow.dispose()}copy(e,t){return super.copy(e,t),this.distance=e.distance,this.decay=e.decay,this.shadow=e.shadow.clone(),this}toJSON(e){let t=super.toJSON(e);return t.object.distance=this.distance,t.object.decay=this.decay,t.object.shadow=this.shadow.toJSON(),t}},io=class extends Ya{constructor(e=-1,t=1,n=1,r=-1,i=.1,a=2e3){super(),this.isOrthographicCamera=!0,this.type=`OrthographicCamera`,this.zoom=1,this.view=null,this.left=e,this.right=t,this.top=n,this.bottom=r,this.near=i,this.far=a,this.updateProjectionMatrix()}copy(e,t){return super.copy(e,t),this.left=e.left,this.right=e.right,this.top=e.top,this.bottom=e.bottom,this.near=e.near,this.far=e.far,this.zoom=e.zoom,this.view=e.view===null?null:Object.assign({},e.view),this}setViewOffset(e,t,n,r,i,a){this.view===null&&(this.view={enabled:!0,fullWidth:1,fullHeight:1,offsetX:0,offsetY:0,width:1,height:1}),this.view.enabled=!0,this.view.fullWidth=e,this.view.fullHeight=t,this.view.offsetX=n,this.view.offsetY=r,this.view.width=i,this.view.height=a,this.updateProjectionMatrix()}clearViewOffset(){this.view!==null&&(this.view.enabled=!1),this.updateProjectionMatrix()}updateProjectionMatrix(){let e=(this.right-this.left)/(2*this.zoom),t=(this.top-this.bottom)/(2*this.zoom),n=(this.right+this.left)/2,r=(this.top+this.bottom)/2,i=n-e,a=n+e,o=r+t,s=r-t;if(this.view!==null&&this.view.enabled){let e=(this.right-this.left)/this.view.fullWidth/this.zoom,t=(this.top-this.bottom)/this.view.fullHeight/this.zoom;i+=e*this.view.offsetX,a=i+e*this.view.width,o-=t*this.view.offsetY,s=o-t*this.view.height}this.projectionMatrix.makeOrthographic(i,a,o,s,this.near,this.far,this.coordinateSystem,this.reversedDepth),this.projectionMatrixInverse.copy(this.projectionMatrix).invert()}toJSON(e){let t=super.toJSON(e);return t.object.zoom=this.zoom,t.object.left=this.left,t.object.right=this.right,t.object.top=this.top,t.object.bottom=this.bottom,t.object.near=this.near,t.object.far=this.far,this.view!==null&&(t.object.view=Object.assign({},this.view)),t}},ao=class extends Ga{constructor(){super(new io(-5,5,5,-5,.5,500)),this.isDirectionalLightShadow=!0}},oo=class extends Va{constructor(e,t){super(e,t),this.isDirectionalLight=!0,this.type=`DirectionalLight`,this.position.copy(pn.DEFAULT_UP),this.updateMatrix(),this.target=new pn,this.shadow=new ao}dispose(){super.dispose(),this.shadow.dispose()}copy(e){return super.copy(e),this.target=e.target.clone(),this.shadow=e.shadow.clone(),this}toJSON(e){let t=super.toJSON(e);return t.object.shadow=this.shadow.toJSON(),t.object.target=this.target.uuid,t}},so=class extends Va{constructor(e,t){super(e,t),this.isAmbientLight=!0,this.type=`AmbientLight`}},co=-90,lo=1,uo=class extends pn{constructor(e,t,n){super(),this.type=`CubeCamera`,this.renderTarget=n,this.coordinateSystem=null,this.activeMipmapLevel=0;let r=new $a(co,lo,e,t);r.layers=this.layers,this.add(r);let i=new $a(co,lo,e,t);i.layers=this.layers,this.add(i);let a=new $a(co,lo,e,t);a.layers=this.layers,this.add(a);let o=new $a(co,lo,e,t);o.layers=this.layers,this.add(o);let s=new $a(co,lo,e,t);s.layers=this.layers,this.add(s);let c=new $a(co,lo,e,t);c.layers=this.layers,this.add(c)}updateCoordinateSystem(){let e=this.coordinateSystem,t=this.children.concat(),[n,r,i,a,o,s]=t;for(let e of t)this.remove(e);if(e===2e3)n.up.set(0,1,0),n.lookAt(1,0,0),r.up.set(0,1,0),r.lookAt(-1,0,0),i.up.set(0,0,-1),i.lookAt(0,1,0),a.up.set(0,0,1),a.lookAt(0,-1,0),o.up.set(0,1,0),o.lookAt(0,0,1),s.up.set(0,1,0),s.lookAt(0,0,-1);else if(e===2001)n.up.set(0,-1,0),n.lookAt(-1,0,0),r.up.set(0,-1,0),r.lookAt(1,0,0),i.up.set(0,0,1),i.lookAt(0,1,0),a.up.set(0,0,-1),a.lookAt(0,-1,0),o.up.set(0,-1,0),o.lookAt(0,0,1),s.up.set(0,-1,0),s.lookAt(0,0,-1);else throw Error(`THREE.CubeCamera.updateCoordinateSystem(): Invalid coordinate system: `+e);for(let e of t)this.add(e),e.updateMatrixWorld()}update(e,t){this.parent===null&&this.updateMatrixWorld();let{renderTarget:n,activeMipmapLevel:r}=this;this.coordinateSystem!==e.coordinateSystem&&(this.coordinateSystem=e.coordinateSystem,this.updateCoordinateSystem());let[i,a,o,s,c,l]=this.children,u=e.getRenderTarget(),d=e.getActiveCubeFace(),f=e.getActiveMipmapLevel(),p=e.xr.enabled;e.xr.enabled=!1;let m=n.texture.generateMipmaps;n.texture.generateMipmaps=!1;let h=!1;h=e.isWebGLRenderer===!0?e.state.buffers.depth.getReversed():e.reversedDepthBuffer,e.setRenderTarget(n,0,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,i),e.setRenderTarget(n,1,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,a),e.setRenderTarget(n,2,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,o),e.setRenderTarget(n,3,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,s),e.setRenderTarget(n,4,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,c),n.texture.generateMipmaps=m,e.setRenderTarget(n,5,r),h&&e.autoClear===!1&&e.clearDepth(),e.render(t,l),e.setRenderTarget(u,d,f),e.xr.enabled=p,n.texture.needsPMREMUpdate=!0}},fo=class extends $a{constructor(e=[]){super(),this.isArrayCamera=!0,this.isMultiViewCamera=!1,this.cameras=e}},po=`\\[\\]\\.:\\/`,mo=RegExp(`[\\[\\]\\.:\\/]`,`g`),ho=`[^\\[\\]\\.:\\/]`,go=`[^`+po.replace(`\\.`,``)+`]`,_o=`((?:WC+[\\/:])*)`.replace(`WC`,ho),vo=`(WCOD+)?`.replace(`WCOD`,go),yo=`(?:\\.(WC+)(?:\\[(.+)\\])?)?`.replace(`WC`,ho),bo=`\\.(WC+)(?:\\[(.+)\\])?`.replace(`WC`,ho),xo=RegExp(`^`+_o+vo+yo+bo+`$`),So=[`material`,`materials`,`bones`,`map`],Co=class{constructor(e,t,n){let r=n||wo.parseTrackName(t);this._targetGroup=e,this._bindings=e.subscribe_(t,r)}getValue(e,t){this.bind();let n=this._targetGroup.nCachedObjects_,r=this._bindings[n];r!==void 0&&r.getValue(e,t)}setValue(e,t){let n=this._bindings;for(let r=this._targetGroup.nCachedObjects_,i=n.length;r!==i;++r)n[r].setValue(e,t)}bind(){let e=this._bindings;for(let t=this._targetGroup.nCachedObjects_,n=e.length;t!==n;++t)e[t].bind()}unbind(){let e=this._bindings;for(let t=this._targetGroup.nCachedObjects_,n=e.length;t!==n;++t)e[t].unbind()}},wo=class e{constructor(t,n,r){this.path=n,this.parsedPath=r||e.parseTrackName(n),this.node=e.findNode(t,this.parsedPath.nodeName),this.rootNode=t,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}static create(t,n,r){return t&&t.isAnimationObjectGroup?new e.Composite(t,n,r):new e(t,n,r)}static sanitizeNodeName(e){return e.replace(/\s/g,`_`).replace(mo,``)}static parseTrackName(e){let t=xo.exec(e);if(t===null)throw Error(`THREE.PropertyBinding: Cannot parse trackName: `+e);let n={nodeName:t[2],objectName:t[3],objectIndex:t[4],propertyName:t[5],propertyIndex:t[6]},r=n.nodeName&&n.nodeName.lastIndexOf(`.`);if(r!==void 0&&r!==-1){let e=n.nodeName.substring(r+1);So.indexOf(e)!==-1&&(n.nodeName=n.nodeName.substring(0,r),n.objectName=e)}if(n.propertyName===null||n.propertyName.length===0)throw Error(`THREE.PropertyBinding: can not parse propertyName from trackName: `+e);return n}static findNode(e,t){if(t===void 0||t===``||t===`.`||t===-1||t===e.name||t===e.uuid)return e;if(e.skeleton){let n=e.skeleton.getBoneByName(t);if(n!==void 0)return n}if(e.children){let n=function(e){for(let r=0;r<e.length;r++){let i=e[r];if(i.name===t||i.uuid===t)return i;let a=n(i.children);if(a)return a}return null},r=n(e.children);if(r)return r}return null}_getValue_unavailable(){}_setValue_unavailable(){}_getValue_direct(e,t){e[t]=this.targetObject[this.propertyName]}_getValue_array(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)e[t++]=n[r]}_getValue_arrayElement(e,t){e[t]=this.resolvedProperty[this.propertyIndex]}_getValue_toArray(e,t){this.resolvedProperty.toArray(e,t)}_setValue_direct(e,t){this.targetObject[this.propertyName]=e[t]}_setValue_direct_setNeedsUpdate(e,t){this.targetObject[this.propertyName]=e[t],this.targetObject.needsUpdate=!0}_setValue_direct_setMatrixWorldNeedsUpdate(e,t){this.targetObject[this.propertyName]=e[t],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_array(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++]}_setValue_array_setNeedsUpdate(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++];this.targetObject.needsUpdate=!0}_setValue_array_setMatrixWorldNeedsUpdate(e,t){let n=this.resolvedProperty;for(let r=0,i=n.length;r!==i;++r)n[r]=e[t++];this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_arrayElement(e,t){this.resolvedProperty[this.propertyIndex]=e[t]}_setValue_arrayElement_setNeedsUpdate(e,t){this.resolvedProperty[this.propertyIndex]=e[t],this.targetObject.needsUpdate=!0}_setValue_arrayElement_setMatrixWorldNeedsUpdate(e,t){this.resolvedProperty[this.propertyIndex]=e[t],this.targetObject.matrixWorldNeedsUpdate=!0}_setValue_fromArray(e,t){this.resolvedProperty.fromArray(e,t)}_setValue_fromArray_setNeedsUpdate(e,t){this.resolvedProperty.fromArray(e,t),this.targetObject.needsUpdate=!0}_setValue_fromArray_setMatrixWorldNeedsUpdate(e,t){this.resolvedProperty.fromArray(e,t),this.targetObject.matrixWorldNeedsUpdate=!0}_getValue_unbound(e,t){this.bind(),this.getValue(e,t)}_setValue_unbound(e,t){this.bind(),this.setValue(e,t)}bind(){let t=this.node,n=this.parsedPath,r=n.objectName,i=n.propertyName,a=n.propertyIndex;if(t||(t=e.findNode(this.rootNode,n.nodeName),this.node=t),this.getValue=this._getValue_unavailable,this.setValue=this._setValue_unavailable,!t){L(`PropertyBinding: No target node found for track: `+this.path+`.`);return}if(r){let e=n.objectIndex;switch(r){case`materials`:if(!t.material){R(`PropertyBinding: Can not bind to material as node does not have a material.`,this);return}if(!t.material.materials){R(`PropertyBinding: Can not bind to material.materials as node.material does not have a materials array.`,this);return}t=t.material.materials;break;case`bones`:if(!t.skeleton){R(`PropertyBinding: Can not bind to bones as node does not have a skeleton.`,this);return}t=t.skeleton.bones;for(let n=0;n<t.length;n++)if(t[n].name===e){e=n;break}break;case`map`:if(`map`in t){t=t.map;break}if(!t.material){R(`PropertyBinding: Can not bind to material as node does not have a material.`,this);return}if(!t.material.map){R(`PropertyBinding: Can not bind to material.map as node.material does not have a map.`,this);return}t=t.material.map;break;default:if(t[r]===void 0){R(`PropertyBinding: Can not bind to objectName of node undefined.`,this);return}t=t[r]}if(e!==void 0){if(t[e]===void 0){R(`PropertyBinding: Trying to bind to objectIndex of objectName, but is undefined.`,this,t);return}t=t[e]}}let o=t[i];if(o===void 0){let e=n.nodeName;R(`PropertyBinding: Trying to update property for track: `+e+`.`+i+` but it wasn't found.`,t);return}let s=this.Versioning.None;this.targetObject=t,t.isMaterial===!0?s=this.Versioning.NeedsUpdate:t.isObject3D===!0&&(s=this.Versioning.MatrixWorldNeedsUpdate);let c=this.BindingType.Direct;if(a!==void 0){if(i===`morphTargetInfluences`){if(!t.geometry){R(`PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.`,this);return}if(!t.geometry.morphAttributes){R(`PropertyBinding: Can not bind to morphTargetInfluences because node does not have a geometry.morphAttributes.`,this);return}t.morphTargetDictionary[a]!==void 0&&(a=t.morphTargetDictionary[a])}c=this.BindingType.ArrayElement,this.resolvedProperty=o,this.propertyIndex=a}else o.fromArray!==void 0&&o.toArray!==void 0?(c=this.BindingType.HasFromToArray,this.resolvedProperty=o):Array.isArray(o)?(c=this.BindingType.EntireArray,this.resolvedProperty=o):this.propertyName=i;this.getValue=this.GetterByBindingType[c],this.setValue=this.SetterByBindingTypeAndVersioning[c][s]}unbind(){this.node=null,this.getValue=this._getValue_unbound,this.setValue=this._setValue_unbound}};wo.Composite=Co,wo.prototype.BindingType={Direct:0,EntireArray:1,ArrayElement:2,HasFromToArray:3},wo.prototype.Versioning={None:0,NeedsUpdate:1,MatrixWorldNeedsUpdate:2},wo.prototype.GetterByBindingType=[wo.prototype._getValue_direct,wo.prototype._getValue_array,wo.prototype._getValue_arrayElement,wo.prototype._getValue_toArray],wo.prototype.SetterByBindingTypeAndVersioning=[[wo.prototype._setValue_direct,wo.prototype._setValue_direct_setNeedsUpdate,wo.prototype._setValue_direct_setMatrixWorldNeedsUpdate],[wo.prototype._setValue_array,wo.prototype._setValue_array_setNeedsUpdate,wo.prototype._setValue_array_setMatrixWorldNeedsUpdate],[wo.prototype._setValue_arrayElement,wo.prototype._setValue_arrayElement_setNeedsUpdate,wo.prototype._setValue_arrayElement_setMatrixWorldNeedsUpdate],[wo.prototype._setValue_fromArray,wo.prototype._setValue_fromArray_setNeedsUpdate,wo.prototype._setValue_fromArray_setMatrixWorldNeedsUpdate]],class e{static{e.prototype.isMatrix2=!0}constructor(e,t,n,r){this.elements=[1,0,0,1],e!==void 0&&this.set(e,t,n,r)}identity(){return this.set(1,0,0,1),this}fromArray(e,t=0){for(let n=0;n<4;n++)this.elements[n]=e[n+t];return this}set(e,t,n,r){let i=this.elements;return i[0]=e,i[2]=t,i[1]=n,i[3]=r,this}};function To(e,t,n,r){let i=Eo(r);switch(n){case D:return e*t;case te:return e*t/i.components*i.byteLength;case j:return e*t/i.components*i.byteLength;case M:return e*t*2/i.components*i.byteLength;case ne:return e*t*2/i.components*i.byteLength;case O:return e*t*3/i.components*i.byteLength;case k:return e*t*4/i.components*i.byteLength;case re:return e*t*4/i.components*i.byteLength;case ie:case ae:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*8;case oe:case se:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case le:case N:return Math.max(e,16)*Math.max(t,8)/4;case ce:case ue:return Math.max(e,8)*Math.max(t,8)/2;case de:case fe:case me:case he:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*8;case pe:case ge:case _e:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case ve:return Math.floor((e+3)/4)*Math.floor((t+3)/4)*16;case ye:return Math.floor((e+4)/5)*Math.floor((t+3)/4)*16;case be:return Math.floor((e+4)/5)*Math.floor((t+4)/5)*16;case xe:return Math.floor((e+5)/6)*Math.floor((t+4)/5)*16;case Se:return Math.floor((e+5)/6)*Math.floor((t+5)/6)*16;case Ce:return Math.floor((e+7)/8)*Math.floor((t+4)/5)*16;case we:return Math.floor((e+7)/8)*Math.floor((t+5)/6)*16;case Te:return Math.floor((e+7)/8)*Math.floor((t+7)/8)*16;case Ee:return Math.floor((e+9)/10)*Math.floor((t+4)/5)*16;case De:return Math.floor((e+9)/10)*Math.floor((t+5)/6)*16;case Oe:return Math.floor((e+9)/10)*Math.floor((t+7)/8)*16;case ke:return Math.floor((e+9)/10)*Math.floor((t+9)/10)*16;case Ae:return Math.floor((e+11)/12)*Math.floor((t+9)/10)*16;case je:return Math.floor((e+11)/12)*Math.floor((t+11)/12)*16;case Me:case Ne:case Pe:return Math.ceil(e/4)*Math.ceil(t/4)*16;case P:case Fe:return Math.ceil(e/4)*Math.ceil(t/4)*8;case Ie:case Le:return Math.ceil(e/4)*Math.ceil(t/4)*16}throw Error(`Unable to determine texture byte length for ${n} format.`)}function Eo(e){switch(e){case m:case h:return{byteLength:1,components:1};case _:case g:case x:return{byteLength:2,components:1};case S:case C:return{byteLength:2,components:4};case y:case v:case b:return{byteLength:4,components:1};case T:case E:return{byteLength:4,components:3}}throw Error(`THREE.TextureUtils: Unknown texture type ${e}.`)}typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`register`,{detail:{revision:`185`}})),typeof window<`u`&&(window.__THREE__?L(`WARNING: Multiple instances of Three.js being imported.`):window.__THREE__=`185`);function Do(){let e=null,t=!1,n=null,r=null;function i(t,a){n(t,a),r=e.requestAnimationFrame(i)}return{start:function(){t!==!0&&n!==null&&e!==null&&(r=e.requestAnimationFrame(i),t=!0)},stop:function(){e!==null&&e.cancelAnimationFrame(r),t=!1},setAnimationLoop:function(e){n=e},setContext:function(t){e=t}}}function Oo(e){let t=new WeakMap;function n(t,n){let r=t.array,i=t.usage,a=r.byteLength,o=e.createBuffer();e.bindBuffer(n,o),e.bufferData(n,r,i),t.onUploadCallback();let s;if(r instanceof Float32Array)s=e.FLOAT;else if(typeof Float16Array<`u`&&r instanceof Float16Array)s=e.HALF_FLOAT;else if(r instanceof Uint16Array)s=t.isFloat16BufferAttribute?e.HALF_FLOAT:e.UNSIGNED_SHORT;else if(r instanceof Int16Array)s=e.SHORT;else if(r instanceof Uint32Array)s=e.UNSIGNED_INT;else if(r instanceof Int32Array)s=e.INT;else if(r instanceof Int8Array)s=e.BYTE;else if(r instanceof Uint8Array)s=e.UNSIGNED_BYTE;else if(r instanceof Uint8ClampedArray)s=e.UNSIGNED_BYTE;else throw Error(`THREE.WebGLAttributes: Unsupported buffer data format: `+r);return{buffer:o,type:s,bytesPerElement:r.BYTES_PER_ELEMENT,version:t.version,size:a}}function r(t,n,r){let i=n.array,a=n.updateRanges;if(e.bindBuffer(r,t),a.length===0)e.bufferSubData(r,0,i);else{a.sort((e,t)=>e.start-t.start);let t=0;for(let e=1;e<a.length;e++){let n=a[t],r=a[e];r.start<=n.start+n.count+1?n.count=Math.max(n.count,r.start+r.count-n.start):(++t,a[t]=r)}a.length=t+1;for(let t=0,n=a.length;t<n;t++){let n=a[t];e.bufferSubData(r,n.start*i.BYTES_PER_ELEMENT,i,n.start,n.count)}n.clearUpdateRanges()}n.onUploadCallback()}function i(e){return e.isInterleavedBufferAttribute&&(e=e.data),t.get(e)}function a(n){n.isInterleavedBufferAttribute&&(n=n.data);let r=t.get(n);r&&(e.deleteBuffer(r.buffer),t.delete(n))}function o(e,i){if(e.isInterleavedBufferAttribute&&(e=e.data),e.isGLBufferAttribute){let n=t.get(e);(!n||n.version<e.version)&&t.set(e,{buffer:e.buffer,type:e.type,bytesPerElement:e.elementSize,version:e.version});return}let a=t.get(e);if(a===void 0)t.set(e,n(e,i));else if(a.version<e.version){if(a.size!==e.array.byteLength)throw Error(`THREE.WebGLAttributes: The size of the buffer attribute's array buffer does not match the original size. Resizing buffer attributes is not supported.`);r(a.buffer,e,i),a.version=e.version}}return{get:i,remove:a,update:o}}var G={alphahash_fragment:`#ifdef USE_ALPHAHASH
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
}`},K={common:{diffuse:{value:new W(16777215)},opacity:{value:1},map:{value:null},mapTransform:{value:new H},alphaMap:{value:null},alphaMapTransform:{value:new H},alphaTest:{value:0}},specularmap:{specularMap:{value:null},specularMapTransform:{value:new H}},envmap:{envMap:{value:null},envMapRotation:{value:new H},reflectivity:{value:1},ior:{value:1.5},refractionRatio:{value:.98},dfgLUT:{value:null}},aomap:{aoMap:{value:null},aoMapIntensity:{value:1},aoMapTransform:{value:new H}},lightmap:{lightMap:{value:null},lightMapIntensity:{value:1},lightMapTransform:{value:new H}},bumpmap:{bumpMap:{value:null},bumpMapTransform:{value:new H},bumpScale:{value:1}},normalmap:{normalMap:{value:null},normalMapTransform:{value:new H},normalScale:{value:new B(1,1)}},displacementmap:{displacementMap:{value:null},displacementMapTransform:{value:new H},displacementScale:{value:1},displacementBias:{value:0}},emissivemap:{emissiveMap:{value:null},emissiveMapTransform:{value:new H}},metalnessmap:{metalnessMap:{value:null},metalnessMapTransform:{value:new H}},roughnessmap:{roughnessMap:{value:null},roughnessMapTransform:{value:new H}},gradientmap:{gradientMap:{value:null}},fog:{fogDensity:{value:25e-5},fogNear:{value:1},fogFar:{value:2e3},fogColor:{value:new W(16777215)}},lights:{ambientLightColor:{value:[]},lightProbe:{value:[]},directionalLights:{value:[],properties:{direction:{},color:{}}},directionalLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},directionalShadowMatrix:{value:[]},spotLights:{value:[],properties:{color:{},position:{},direction:{},distance:{},coneCos:{},penumbraCos:{},decay:{}}},spotLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{}}},spotLightMap:{value:[]},spotLightMatrix:{value:[]},pointLights:{value:[],properties:{color:{},position:{},decay:{},distance:{}}},pointLightShadows:{value:[],properties:{shadowIntensity:1,shadowBias:{},shadowNormalBias:{},shadowRadius:{},shadowMapSize:{},shadowCameraNear:{},shadowCameraFar:{}}},pointShadowMatrix:{value:[]},hemisphereLights:{value:[],properties:{direction:{},skyColor:{},groundColor:{}}},rectAreaLights:{value:[],properties:{color:{},position:{},width:{},height:{}}},ltc_1:{value:null},ltc_2:{value:null},probesSH:{value:null},probesMin:{value:new V},probesMax:{value:new V},probesResolution:{value:new V}},points:{diffuse:{value:new W(16777215)},opacity:{value:1},size:{value:1},scale:{value:1},map:{value:null},alphaMap:{value:null},alphaMapTransform:{value:new H},alphaTest:{value:0},uvTransform:{value:new H}},sprite:{diffuse:{value:new W(16777215)},opacity:{value:1},center:{value:new B(.5,.5)},rotation:{value:0},map:{value:null},mapTransform:{value:new H},alphaMap:{value:null},alphaMapTransform:{value:new H},alphaTest:{value:0}}},ko={basic:{uniforms:fa([K.common,K.specularmap,K.envmap,K.aomap,K.lightmap,K.fog]),vertexShader:G.meshbasic_vert,fragmentShader:G.meshbasic_frag},lambert:{uniforms:fa([K.common,K.specularmap,K.envmap,K.aomap,K.lightmap,K.emissivemap,K.bumpmap,K.normalmap,K.displacementmap,K.fog,K.lights,{emissive:{value:new W(0)},envMapIntensity:{value:1}}]),vertexShader:G.meshlambert_vert,fragmentShader:G.meshlambert_frag},phong:{uniforms:fa([K.common,K.specularmap,K.envmap,K.aomap,K.lightmap,K.emissivemap,K.bumpmap,K.normalmap,K.displacementmap,K.fog,K.lights,{emissive:{value:new W(0)},specular:{value:new W(1118481)},shininess:{value:30},envMapIntensity:{value:1}}]),vertexShader:G.meshphong_vert,fragmentShader:G.meshphong_frag},standard:{uniforms:fa([K.common,K.envmap,K.aomap,K.lightmap,K.emissivemap,K.bumpmap,K.normalmap,K.displacementmap,K.roughnessmap,K.metalnessmap,K.fog,K.lights,{emissive:{value:new W(0)},roughness:{value:1},metalness:{value:0},envMapIntensity:{value:1}}]),vertexShader:G.meshphysical_vert,fragmentShader:G.meshphysical_frag},toon:{uniforms:fa([K.common,K.aomap,K.lightmap,K.emissivemap,K.bumpmap,K.normalmap,K.displacementmap,K.gradientmap,K.fog,K.lights,{emissive:{value:new W(0)}}]),vertexShader:G.meshtoon_vert,fragmentShader:G.meshtoon_frag},matcap:{uniforms:fa([K.common,K.bumpmap,K.normalmap,K.displacementmap,K.fog,{matcap:{value:null}}]),vertexShader:G.meshmatcap_vert,fragmentShader:G.meshmatcap_frag},points:{uniforms:fa([K.points,K.fog]),vertexShader:G.points_vert,fragmentShader:G.points_frag},dashed:{uniforms:fa([K.common,K.fog,{scale:{value:1},dashSize:{value:1},totalSize:{value:2}}]),vertexShader:G.linedashed_vert,fragmentShader:G.linedashed_frag},depth:{uniforms:fa([K.common,K.displacementmap]),vertexShader:G.depth_vert,fragmentShader:G.depth_frag},normal:{uniforms:fa([K.common,K.bumpmap,K.normalmap,K.displacementmap,{opacity:{value:1}}]),vertexShader:G.meshnormal_vert,fragmentShader:G.meshnormal_frag},sprite:{uniforms:fa([K.sprite,K.fog]),vertexShader:G.sprite_vert,fragmentShader:G.sprite_frag},background:{uniforms:{uvTransform:{value:new H},t2D:{value:null},backgroundIntensity:{value:1}},vertexShader:G.background_vert,fragmentShader:G.background_frag},backgroundCube:{uniforms:{envMap:{value:null},backgroundBlurriness:{value:0},backgroundIntensity:{value:1},backgroundRotation:{value:new H}},vertexShader:G.backgroundCube_vert,fragmentShader:G.backgroundCube_frag},cube:{uniforms:{tCube:{value:null},tFlip:{value:-1},opacity:{value:1}},vertexShader:G.cube_vert,fragmentShader:G.cube_frag},equirect:{uniforms:{tEquirect:{value:null}},vertexShader:G.equirect_vert,fragmentShader:G.equirect_frag},distance:{uniforms:fa([K.common,K.displacementmap,{referencePosition:{value:new V},nearDistance:{value:1},farDistance:{value:1e3}}]),vertexShader:G.distance_vert,fragmentShader:G.distance_frag},shadow:{uniforms:fa([K.lights,K.fog,{color:{value:new W(0)},opacity:{value:1}}]),vertexShader:G.shadow_vert,fragmentShader:G.shadow_frag}};ko.physical={uniforms:fa([ko.standard.uniforms,{clearcoat:{value:0},clearcoatMap:{value:null},clearcoatMapTransform:{value:new H},clearcoatNormalMap:{value:null},clearcoatNormalMapTransform:{value:new H},clearcoatNormalScale:{value:new B(1,1)},clearcoatRoughness:{value:0},clearcoatRoughnessMap:{value:null},clearcoatRoughnessMapTransform:{value:new H},dispersion:{value:0},iridescence:{value:0},iridescenceMap:{value:null},iridescenceMapTransform:{value:new H},iridescenceIOR:{value:1.3},iridescenceThicknessMinimum:{value:100},iridescenceThicknessMaximum:{value:400},iridescenceThicknessMap:{value:null},iridescenceThicknessMapTransform:{value:new H},sheen:{value:0},sheenColor:{value:new W(0)},sheenColorMap:{value:null},sheenColorMapTransform:{value:new H},sheenRoughness:{value:1},sheenRoughnessMap:{value:null},sheenRoughnessMapTransform:{value:new H},transmission:{value:0},transmissionMap:{value:null},transmissionMapTransform:{value:new H},transmissionSamplerSize:{value:new B},transmissionSamplerMap:{value:null},thickness:{value:0},thicknessMap:{value:null},thicknessMapTransform:{value:new H},attenuationDistance:{value:0},attenuationColor:{value:new W(0)},specularColor:{value:new W(1,1,1)},specularColorMap:{value:null},specularColorMapTransform:{value:new H},specularIntensity:{value:1},specularIntensityMap:{value:null},specularIntensityMapTransform:{value:new H},anisotropyVector:{value:new B},anisotropyMap:{value:null},anisotropyMapTransform:{value:new H}}]),vertexShader:G.meshphysical_vert,fragmentShader:G.meshphysical_frag};var Ao={r:0,b:0,g:0},jo=new U,Mo=new H;Mo.set(-1,0,0,0,1,0,0,0,1);function No(e,t,n,r,i,a){let o=new W(0),s=i===!0?0:1,c,l,u=null,d=0,f=null;function p(e){let n=e.isScene===!0?e.background:null;if(n&&n.isTexture){let r=e.backgroundBlurriness>0;n=t.get(n,r)}return n}function m(t){let r=!1,i=p(t);i===null?g(o,s):i&&i.isColor&&(g(i,1),r=!0);let c=e.xr.getEnvironmentBlendMode();c===`additive`?n.buffers.color.setClear(0,0,0,1,a):c===`alpha-blend`&&n.buffers.color.setClear(0,0,0,0,a),(e.autoClear||r)&&(n.buffers.depth.setTest(!0),n.buffers.depth.setMask(!0),n.buffers.color.setMask(!0),e.clear(e.autoClearColor,e.autoClearDepth,e.autoClearStencil))}function h(t,n){let i=p(n);i&&(i.isCubeTexture||i.mapping===306)?(l===void 0&&(l=new Kr(new xi(1,1,1),new ya({name:`BackgroundCubeMaterial`,uniforms:da(ko.backgroundCube.uniforms),vertexShader:ko.backgroundCube.vertexShader,fragmentShader:ko.backgroundCube.fragmentShader,side:1,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),l.geometry.deleteAttribute(`normal`),l.geometry.deleteAttribute(`uv`),l.onBeforeRender=function(e,t,n){this.matrixWorld.copyPosition(n.matrixWorld)},Object.defineProperty(l.material,"envMap",{get:function(){return this.uniforms.envMap.value}}),r.update(l)),l.material.uniforms.envMap.value=i,l.material.uniforms.backgroundBlurriness.value=n.backgroundBlurriness,l.material.uniforms.backgroundIntensity.value=n.backgroundIntensity,l.material.uniforms.backgroundRotation.value.setFromMatrix4(jo.makeRotationFromEuler(n.backgroundRotation)).transpose(),i.isCubeTexture&&i.isRenderTargetTexture===!1&&l.material.uniforms.backgroundRotation.value.premultiply(Mo),l.material.toneMapped=wt.getTransfer(i.colorSpace)!==qe,(u!==i||d!==i.version||f!==e.toneMapping)&&(l.material.needsUpdate=!0,u=i,d=i.version,f=e.toneMapping),l.layers.enableAll(),t.unshift(l,l.geometry,l.material,0,0,null)):i&&i.isTexture&&(c===void 0&&(c=new Kr(new ua(2,2),new ya({name:`BackgroundMaterial`,uniforms:da(ko.background.uniforms),vertexShader:ko.background.vertexShader,fragmentShader:ko.background.fragmentShader,side:0,depthTest:!1,depthWrite:!1,fog:!1,allowOverride:!1})),c.geometry.deleteAttribute(`normal`),Object.defineProperty(c.material,"map",{get:function(){return this.uniforms.t2D.value}}),r.update(c)),c.material.uniforms.t2D.value=i,c.material.uniforms.backgroundIntensity.value=n.backgroundIntensity,c.material.toneMapped=wt.getTransfer(i.colorSpace)!==qe,i.matrixAutoUpdate===!0&&i.updateMatrix(),c.material.uniforms.uvTransform.value.copy(i.matrix),(u!==i||d!==i.version||f!==e.toneMapping)&&(c.material.needsUpdate=!0,u=i,d=i.version,f=e.toneMapping),c.layers.enableAll(),t.unshift(c,c.geometry,c.material,0,0,null))}function g(t,r){t.getRGB(Ao,ha(e)),n.buffers.color.setClear(Ao.r,Ao.g,Ao.b,r,a)}function _(){l!==void 0&&(l.geometry.dispose(),l.material.dispose(),l=void 0),c!==void 0&&(c.geometry.dispose(),c.material.dispose(),c=void 0)}return{getClearColor:function(){return o},setClearColor:function(e,t=1){o.set(e),s=t,g(o,s)},getClearAlpha:function(){return s},setClearAlpha:function(e){s=e,g(o,s)},render:m,addToRenderList:h,dispose:_}}function Po(e,t){let n=e.getParameter(e.MAX_VERTEX_ATTRIBS),r={},i=f(null),a=i,o=!1;function s(n,r,i,s,c){let u=!1,f=d(n,s,i,r);a!==f&&(a=f,l(a.object)),u=p(n,s,i,c),u&&m(n,s,i,c),c!==null&&t.update(c,e.ELEMENT_ARRAY_BUFFER),(u||o)&&(o=!1,b(n,r,i,s),c!==null&&e.bindBuffer(e.ELEMENT_ARRAY_BUFFER,t.get(c).buffer))}function c(){return e.createVertexArray()}function l(t){return e.bindVertexArray(t)}function u(t){return e.deleteVertexArray(t)}function d(e,t,n,i){let a=i.wireframe===!0,o=r[t.id];o===void 0&&(o={},r[t.id]=o);let s=e.isInstancedMesh===!0?e.id:0,l=o[s];l===void 0&&(l={},o[s]=l);let u=l[n.id];u===void 0&&(u={},l[n.id]=u);let d=u[a];return d===void 0&&(d=f(c()),u[a]=d),d}function f(e){let t=[],r=[],i=[];for(let e=0;e<n;e++)t[e]=0,r[e]=0,i[e]=0;return{geometry:null,program:null,wireframe:!1,newAttributes:t,enabledAttributes:r,attributeDivisors:i,object:e,attributes:{},index:null}}function p(e,t,n,r){let i=a.attributes,o=t.attributes,s=0,c=n.getAttributes();for(let t in c)if(c[t].location>=0){let n=i[t],r=o[t];if(r===void 0&&(t===`instanceMatrix`&&e.instanceMatrix&&(r=e.instanceMatrix),t===`instanceColor`&&e.instanceColor&&(r=e.instanceColor)),n===void 0||n.attribute!==r||r&&n.data!==r.data)return!0;s++}return a.attributesNum!==s||a.index!==r}function m(e,t,n,r){let i={},o=t.attributes,s=0,c=n.getAttributes();for(let t in c)if(c[t].location>=0){let n=o[t];n===void 0&&(t===`instanceMatrix`&&e.instanceMatrix&&(n=e.instanceMatrix),t===`instanceColor`&&e.instanceColor&&(n=e.instanceColor));let r={};r.attribute=n,n&&n.data&&(r.data=n.data),i[t]=r,s++}a.attributes=i,a.attributesNum=s,a.index=r}function h(){let e=a.newAttributes;for(let t=0,n=e.length;t<n;t++)e[t]=0}function g(e){_(e,0)}function _(t,n){let r=a.newAttributes,i=a.enabledAttributes,o=a.attributeDivisors;r[t]=1,i[t]===0&&(e.enableVertexAttribArray(t),i[t]=1),o[t]!==n&&(e.vertexAttribDivisor(t,n),o[t]=n)}function v(){let t=a.newAttributes,n=a.enabledAttributes;for(let r=0,i=n.length;r<i;r++)n[r]!==t[r]&&(e.disableVertexAttribArray(r),n[r]=0)}function y(t,n,r,i,a,o,s){s===!0?e.vertexAttribIPointer(t,n,r,a,o):e.vertexAttribPointer(t,n,r,i,a,o)}function b(n,r,i,a){h();let o=a.attributes,s=i.getAttributes(),c=r.defaultAttributeValues;for(let r in s){let i=s[r];if(i.location>=0){let s=o[r];if(s===void 0&&(r===`instanceMatrix`&&n.instanceMatrix&&(s=n.instanceMatrix),r===`instanceColor`&&n.instanceColor&&(s=n.instanceColor)),s!==void 0){let r=s.normalized,o=s.itemSize,c=t.get(s);if(c===void 0)continue;let l=c.buffer,u=c.type,d=c.bytesPerElement,f=u===e.INT||u===e.UNSIGNED_INT||s.gpuType===1013;if(s.isInterleavedBufferAttribute){let t=s.data,c=t.stride,p=s.offset;if(t.isInstancedInterleavedBuffer){for(let e=0;e<i.locationSize;e++)_(i.location+e,t.meshPerAttribute);n.isInstancedMesh!==!0&&a._maxInstanceCount===void 0&&(a._maxInstanceCount=t.meshPerAttribute*t.count)}else for(let e=0;e<i.locationSize;e++)g(i.location+e);e.bindBuffer(e.ARRAY_BUFFER,l);for(let e=0;e<i.locationSize;e++)y(i.location+e,o/i.locationSize,u,r,c*d,(p+o/i.locationSize*e)*d,f)}else{if(s.isInstancedBufferAttribute){for(let e=0;e<i.locationSize;e++)_(i.location+e,s.meshPerAttribute);n.isInstancedMesh!==!0&&a._maxInstanceCount===void 0&&(a._maxInstanceCount=s.meshPerAttribute*s.count)}else for(let e=0;e<i.locationSize;e++)g(i.location+e);e.bindBuffer(e.ARRAY_BUFFER,l);for(let e=0;e<i.locationSize;e++)y(i.location+e,o/i.locationSize,u,r,o*d,o/i.locationSize*e*d,f)}}else if(c!==void 0){let t=c[r];if(t!==void 0)switch(t.length){case 2:e.vertexAttrib2fv(i.location,t);break;case 3:e.vertexAttrib3fv(i.location,t);break;case 4:e.vertexAttrib4fv(i.location,t);break;default:e.vertexAttrib1fv(i.location,t)}}}}v()}function x(){T();for(let e in r){let t=r[e];for(let e in t){let n=t[e];for(let e in n){let t=n[e];for(let e in t)u(t[e].object),delete t[e];delete n[e]}}delete r[e]}}function S(e){if(r[e.id]===void 0)return;let t=r[e.id];for(let e in t){let n=t[e];for(let e in n){let t=n[e];for(let e in t)u(t[e].object),delete t[e];delete n[e]}}delete r[e.id]}function C(e){for(let t in r){let n=r[t];for(let t in n){let r=n[t];if(r[e.id]===void 0)continue;let i=r[e.id];for(let e in i)u(i[e].object),delete i[e];delete r[e.id]}}}function w(e){for(let t in r){let n=r[t],i=e.isInstancedMesh===!0?e.id:0,a=n[i];if(a!==void 0){for(let e in a){let t=a[e];for(let e in t)u(t[e].object),delete t[e];delete a[e]}delete n[i],Object.keys(n).length===0&&delete r[t]}}}function T(){E(),o=!0,a!==i&&(a=i,l(a.object))}function E(){i.geometry=null,i.program=null,i.wireframe=!1}return{setup:s,reset:T,resetDefaultState:E,dispose:x,releaseStatesOfGeometry:S,releaseStatesOfObject:w,releaseStatesOfProgram:C,initAttributes:h,enableAttribute:g,disableUnusedAttributes:v}}function Fo(e,t,n){let r;function i(e){r=e}function a(t,i){e.drawArrays(r,t,i),n.update(i,r,1)}function o(t,i,a){a!==0&&(e.drawArraysInstanced(r,t,i,a),n.update(i,r,a))}function s(e,i,a){if(a===0)return;t.get(`WEBGL_multi_draw`).multiDrawArraysWEBGL(r,e,0,i,0,a);let o=0;for(let e=0;e<a;e++)o+=i[e];n.update(o,r,1)}this.setMode=i,this.render=a,this.renderInstances=o,this.renderMultiDraw=s}function Io(e,t,n,r){let i;function a(){if(i!==void 0)return i;if(t.has(`EXT_texture_filter_anisotropic`)===!0){let n=t.get(`EXT_texture_filter_anisotropic`);i=e.getParameter(n.MAX_TEXTURE_MAX_ANISOTROPY_EXT)}else i=0;return i}function o(t){return!(t!==1023&&r.convert(t)!==e.getParameter(e.IMPLEMENTATION_COLOR_READ_FORMAT))}function s(n){let i=n===1016&&(t.has(`EXT_color_buffer_half_float`)||t.has(`EXT_color_buffer_float`));return!(n!==1009&&r.convert(n)!==e.getParameter(e.IMPLEMENTATION_COLOR_READ_TYPE)&&n!==1015&&!i)}function c(t){if(t===`highp`){if(e.getShaderPrecisionFormat(e.VERTEX_SHADER,e.HIGH_FLOAT).precision>0&&e.getShaderPrecisionFormat(e.FRAGMENT_SHADER,e.HIGH_FLOAT).precision>0)return`highp`;t=`mediump`}return t===`mediump`&&e.getShaderPrecisionFormat(e.VERTEX_SHADER,e.MEDIUM_FLOAT).precision>0&&e.getShaderPrecisionFormat(e.FRAGMENT_SHADER,e.MEDIUM_FLOAT).precision>0?`mediump`:`lowp`}let l=n.precision===void 0?`highp`:n.precision,u=c(l);u!==l&&(L(`WebGLRenderer:`,l,`not supported, using`,u,`instead.`),l=u);let d=n.logarithmicDepthBuffer===!0,f=n.reversedDepthBuffer===!0&&t.has(`EXT_clip_control`);n.reversedDepthBuffer===!0&&f===!1&&L(`WebGLRenderer: Unable to use reversed depth buffer due to missing EXT_clip_control extension. Fallback to default depth buffer.`);let p=e.getParameter(e.MAX_TEXTURE_IMAGE_UNITS),m=e.getParameter(e.MAX_VERTEX_TEXTURE_IMAGE_UNITS),h=e.getParameter(e.MAX_TEXTURE_SIZE),g=e.getParameter(e.MAX_CUBE_MAP_TEXTURE_SIZE),_=e.getParameter(e.MAX_VERTEX_ATTRIBS),v=e.getParameter(e.MAX_VERTEX_UNIFORM_VECTORS),y=e.getParameter(e.MAX_VARYING_VECTORS),b=e.getParameter(e.MAX_FRAGMENT_UNIFORM_VECTORS),x=e.getParameter(e.MAX_SAMPLES),S=e.getParameter(e.SAMPLES);return{isWebGL2:!0,getMaxAnisotropy:a,getMaxPrecision:c,textureFormatReadable:o,textureTypeReadable:s,precision:l,logarithmicDepthBuffer:d,reversedDepthBuffer:f,maxTextures:p,maxVertexTextures:m,maxTextureSize:h,maxCubemapSize:g,maxAttributes:_,maxVertexUniforms:v,maxVaryings:y,maxFragmentUniforms:b,maxSamples:x,samples:S}}function Lo(e){let t=this,n=null,r=0,i=!1,a=!1,o=new $r,s=new H,c={value:null,needsUpdate:!1};this.uniform=c,this.numPlanes=0,this.numIntersection=0,this.init=function(e,t){let n=e.length!==0||t||r!==0||i;return i=t,r=e.length,n},this.beginShadows=function(){a=!0,u(null)},this.endShadows=function(){a=!1},this.setGlobalState=function(e,t){n=u(e,t,0)},this.setState=function(t,o,s){let d=t.clippingPlanes,f=t.clipIntersection,p=t.clipShadows,m=e.get(t);if(!i||d===null||d.length===0||a&&!p)a?u(null):l();else{let e=a?0:r,t=e*4,i=m.clippingState||null;c.value=i,i=u(d,o,t,s);for(let e=0;e!==t;++e)i[e]=n[e];m.clippingState=i,this.numIntersection=f?this.numPlanes:0,this.numPlanes+=e}};function l(){c.value!==n&&(c.value=n,c.needsUpdate=r>0),t.numPlanes=r,t.numIntersection=0}function u(e,n,r,i){let a=e===null?0:e.length,l=null;if(a!==0){if(l=c.value,i!==!0||l===null){let t=r+a*4,i=n.matrixWorldInverse;s.getNormalMatrix(i),(l===null||l.length<t)&&(l=new Float32Array(t));for(let t=0,n=r;t!==a;++t,n+=4)o.copy(e[t]).applyMatrix4(i,s),o.normal.toArray(l,n),l[n+3]=o.constant}c.value=l,c.needsUpdate=!0}return t.numPlanes=a,t.numIntersection=0,l}}var Ro=4,zo=[.125,.215,.35,.446,.526,.582],Bo=20,Vo=256,Ho=new io,Uo=new W,Wo=null,Go=0,Ko=0,qo=!1,Jo=new V,Yo=class{constructor(e){this._renderer=e,this._pingPongRenderTarget=null,this._lodMax=0,this._cubeSize=0,this._sizeLods=[],this._sigmas=[],this._lodMeshes=[],this._backgroundBox=null,this._cubemapMaterial=null,this._equirectMaterial=null,this._blurMaterial=null,this._ggxMaterial=null}fromScene(e,t=0,n=.1,r=100,i={}){let{size:a=256,position:o=Jo}=i;Wo=this._renderer.getRenderTarget(),Go=this._renderer.getActiveCubeFace(),Ko=this._renderer.getActiveMipmapLevel(),qo=this._renderer.xr.enabled,this._renderer.xr.enabled=!1,this._setSize(a);let s=this._allocateTargets();return s.depthBuffer=!0,this._sceneToCubeUV(e,n,r,s,o),t>0&&this._blur(s,0,0,t),this._applyPMREM(s),this._cleanup(s),s}fromEquirectangular(e,t=null){return this._fromTexture(e,t)}fromCubemap(e,t=null){return this._fromTexture(e,t)}compileCubemapShader(){this._cubemapMaterial===null&&(this._cubemapMaterial=ns(),this._compileMaterial(this._cubemapMaterial))}compileEquirectangularShader(){this._equirectMaterial===null&&(this._equirectMaterial=ts(),this._compileMaterial(this._equirectMaterial))}dispose(){this._dispose(),this._cubemapMaterial!==null&&this._cubemapMaterial.dispose(),this._equirectMaterial!==null&&this._equirectMaterial.dispose(),this._backgroundBox!==null&&(this._backgroundBox.geometry.dispose(),this._backgroundBox.material.dispose())}_setSize(e){this._lodMax=Math.floor(Math.log2(e)),this._cubeSize=2**this._lodMax}_dispose(){this._blurMaterial!==null&&this._blurMaterial.dispose(),this._ggxMaterial!==null&&this._ggxMaterial.dispose(),this._pingPongRenderTarget!==null&&this._pingPongRenderTarget.dispose();for(let e=0;e<this._lodMeshes.length;e++)this._lodMeshes[e].geometry.dispose()}_cleanup(e){this._renderer.setRenderTarget(Wo,Go,Ko),this._renderer.xr.enabled=qo,e.scissorTest=!1,Qo(e,0,0,e.width,e.height)}_fromTexture(e,t){e.mapping===301||e.mapping===302?this._setSize(e.image.length===0?16:e.image[0].width||e.image[0].image.width):this._setSize(e.image.width/4),Wo=this._renderer.getRenderTarget(),Go=this._renderer.getActiveCubeFace(),Ko=this._renderer.getActiveMipmapLevel(),qo=this._renderer.xr.enabled,this._renderer.xr.enabled=!1;let n=t||this._allocateTargets();return this._textureToCubeUV(e,n),this._applyPMREM(n),this._cleanup(n),n}_allocateTargets(){let e=3*Math.max(this._cubeSize,112),t=4*this._cubeSize,n={magFilter:d,minFilter:d,generateMipmaps:!1,type:x,format:k,colorSpace:Ge,depthBuffer:!1},r=Zo(e,t,n);if(this._pingPongRenderTarget===null||this._pingPongRenderTarget.width!==e||this._pingPongRenderTarget.height!==t){this._pingPongRenderTarget!==null&&this._dispose(),this._pingPongRenderTarget=Zo(e,t,n);let{_lodMax:r}=this;({lodMeshes:this._lodMeshes,sizeLods:this._sizeLods,sigmas:this._sigmas}=Xo(r)),this._blurMaterial=es(r,e,t),this._ggxMaterial=$o(r,e,t)}return r}_compileMaterial(e){let t=new Kr(new Cr,e);this._renderer.compile(t,Ho)}_sceneToCubeUV(e,t,n,r,i){let a=new $a(90,1,t,n),o=[1,-1,1,1,1,1],s=[1,1,1,-1,-1,-1],c=this._renderer,l=c.autoClear,u=c.toneMapping;c.getClearColor(Uo),c.toneMapping=0,c.autoClear=!1,c.state.buffers.depth.getReversed()&&(c.setRenderTarget(r),c.clearDepth(),c.setRenderTarget(null)),this._backgroundBox===null&&(this._backgroundBox=new Kr(new xi,new Pr({name:`PMREM.Background`,side:1,depthWrite:!1,depthTest:!1})));let d=this._backgroundBox,f=d.material,p=!1,m=e.background;m?m.isColor&&(f.color.copy(m),e.background=null,p=!0):(f.color.copy(Uo),p=!0);for(let t=0;t<6;t++){let n=t%3;n===0?(a.up.set(0,o[t],0),a.position.set(i.x,i.y,i.z),a.lookAt(i.x+s[t],i.y,i.z)):n===1?(a.up.set(0,0,o[t]),a.position.set(i.x,i.y,i.z),a.lookAt(i.x,i.y+s[t],i.z)):(a.up.set(0,o[t],0),a.position.set(i.x,i.y,i.z),a.lookAt(i.x,i.y,i.z+s[t]));let l=this._cubeSize;Qo(r,n*l,t>2?l:0,l,l),c.setRenderTarget(r),p&&c.render(d,a),c.render(e,a)}c.toneMapping=u,c.autoClear=l,e.background=m}_textureToCubeUV(e,t){let n=this._renderer,r=e.mapping===301||e.mapping===302;r?(this._cubemapMaterial===null&&(this._cubemapMaterial=ns()),this._cubemapMaterial.uniforms.flipEnvMap.value=e.isRenderTargetTexture===!1?-1:1):this._equirectMaterial===null&&(this._equirectMaterial=ts());let i=r?this._cubemapMaterial:this._equirectMaterial,a=this._lodMeshes[0];a.material=i;let o=i.uniforms;o.envMap.value=e;let s=this._cubeSize;Qo(t,0,0,3*s,2*s),n.setRenderTarget(t),n.render(a,Ho)}_applyPMREM(e){let t=this._renderer,n=t.autoClear;t.autoClear=!1;let r=this._lodMeshes.length;for(let t=1;t<r;t++)this._applyGGXFilter(e,t-1,t);t.autoClear=n}_applyGGXFilter(e,t,n){let r=this._renderer,i=this._pingPongRenderTarget,a=this._ggxMaterial,o=this._lodMeshes[n];o.material=a;let s=a.uniforms,c=n/(this._lodMeshes.length-1),l=t/(this._lodMeshes.length-1),u=Math.sqrt(c*c-l*l)*(0+c*1.25),{_lodMax:d}=this,f=this._sizeLods[n],p=3*f*(n>d-Ro?n-d+Ro:0),m=4*(this._cubeSize-f);s.envMap.value=e.texture,s.roughness.value=u,s.mipInt.value=d-t,Qo(i,p,m,3*f,2*f),r.setRenderTarget(i),r.render(o,Ho),s.envMap.value=i.texture,s.roughness.value=0,s.mipInt.value=d-n,Qo(e,p,m,3*f,2*f),r.setRenderTarget(e),r.render(o,Ho)}_blur(e,t,n,r,i){let a=this._pingPongRenderTarget;this._halfBlur(e,a,t,n,r,`latitudinal`,i),this._halfBlur(a,e,n,n,r,`longitudinal`,i)}_halfBlur(e,t,n,r,i,a,o){let s=this._renderer,c=this._blurMaterial;a!==`latitudinal`&&a!==`longitudinal`&&R(`blur direction must be either latitudinal or longitudinal!`);let l=this._lodMeshes[r];l.material=c;let u=c.uniforms,d=this._sizeLods[n]-1,f=isFinite(i)?Math.PI/(2*d):2*Math.PI/(2*Bo-1),p=i/f,m=isFinite(i)?1+Math.floor(3*p):Bo;m>Bo&&L(`sigmaRadians, ${i}, is too large and will clip, as it requested ${m} samples when the maximum is set to ${Bo}`);let h=[],g=0;for(let e=0;e<Bo;++e){let t=e/p,n=Math.exp(-t*t/2);h.push(n),e===0?g+=n:e<m&&(g+=2*n)}for(let e=0;e<h.length;e++)h[e]=h[e]/g;u.envMap.value=e.texture,u.samples.value=m,u.weights.value=h,u.latitudinal.value=a===`latitudinal`,o&&(u.poleAxis.value=o);let{_lodMax:_}=this;u.dTheta.value=f,u.mipInt.value=_-n;let v=this._sizeLods[r];Qo(t,3*v*(r>_-Ro?r-_+Ro:0),4*(this._cubeSize-v),3*v,2*v),s.setRenderTarget(t),s.render(l,Ho)}};function Xo(e){let t=[],n=[],r=[],i=e,a=e-Ro+1+zo.length;for(let o=0;o<a;o++){let a=2**i;t.push(a);let s=1/a;o>e-Ro?s=zo[o-e+Ro-1]:o===0&&(s=0),n.push(s);let c=1/(a-2),l=-c,u=1+c,d=[l,l,u,l,u,u,l,l,u,u,l,u],f=new Float32Array(108),p=new Float32Array(72),m=new Float32Array(36);for(let e=0;e<6;e++){let t=e%3*2/3-1,n=e>2?0:-1,r=[t,n,0,t+2/3,n,0,t+2/3,n+1,0,t,n,0,t+2/3,n+1,0,t,n+1,0];f.set(r,18*e),p.set(d,12*e);let i=[e,e,e,e,e,e];m.set(i,6*e)}let h=new Cr;h.setAttribute(`position`,new cr(f,3)),h.setAttribute(`uv`,new cr(p,2)),h.setAttribute(`faceIndex`,new cr(m,1)),r.push(new Kr(h,null)),i>Ro&&i--}return{lodMeshes:r,sizeLods:t,sigmas:n}}function Zo(e,t,n){let r=new Lt(e,t,n);return r.texture.mapping=306,r.texture.name=`PMREM.cubeUv`,r.scissorTest=!0,r}function Qo(e,t,n,r,i){e.viewport.set(t,n,r,i),e.scissor.set(t,n,r,i)}function $o(e,t,n){return new ya({name:`PMREMGGXConvolution`,defines:{GGX_SAMPLES:Vo,CUBEUV_TEXEL_WIDTH:1/t,CUBEUV_TEXEL_HEIGHT:1/n,CUBEUV_MAX_MIP:`${e}.0`},uniforms:{envMap:{value:null},roughness:{value:0},mipInt:{value:0}},vertexShader:rs(),fragmentShader:`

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
		`,blending:0,depthTest:!1,depthWrite:!1})}function es(e,t,n){let r=new Float32Array(Bo),i=new V(0,1,0);return new ya({name:`SphericalGaussianBlur`,defines:{n:Bo,CUBEUV_TEXEL_WIDTH:1/t,CUBEUV_TEXEL_HEIGHT:1/n,CUBEUV_MAX_MIP:`${e}.0`},uniforms:{envMap:{value:null},samples:{value:1},weights:{value:r},latitudinal:{value:!1},dTheta:{value:0},mipInt:{value:0},poleAxis:{value:i}},vertexShader:rs(),fragmentShader:`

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
		`,blending:0,depthTest:!1,depthWrite:!1})}function ts(){return new ya({name:`EquirectangularToCubeUV`,uniforms:{envMap:{value:null}},vertexShader:rs(),fragmentShader:`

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
		`,blending:0,depthTest:!1,depthWrite:!1})}function ns(){return new ya({name:`CubemapToCubeUV`,uniforms:{envMap:{value:null},flipEnvMap:{value:-1}},vertexShader:rs(),fragmentShader:`

			precision mediump float;
			precision mediump int;

			uniform float flipEnvMap;

			varying vec3 vOutputDirection;

			uniform samplerCube envMap;

			void main() {

				gl_FragColor = textureCube( envMap, vec3( flipEnvMap * vOutputDirection.x, vOutputDirection.yz ) );

			}
		`,blending:0,depthTest:!1,depthWrite:!1})}function rs(){return`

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
	`}var is=class extends Lt{constructor(e=1,t={}){super(e,e,t),this.isWebGLCubeRenderTarget=!0;let n={width:e,height:e,depth:1},r=[n,n,n,n,n,n];this.texture=new _i(r),this._setTextureOptions(t),this.texture.isRenderTargetTexture=!0}fromEquirectangularTexture(e,t){this.texture.type=t.type,this.texture.colorSpace=t.colorSpace,this.texture.generateMipmaps=t.generateMipmaps,this.texture.minFilter=t.minFilter,this.texture.magFilter=t.magFilter;let n={uniforms:{tEquirect:{value:null}},vertexShader:`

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
			`},r=new xi(5,5,5),i=new ya({name:`CubemapFromEquirect`,uniforms:da(n.uniforms),vertexShader:n.vertexShader,fragmentShader:n.fragmentShader,side:1,blending:0});i.uniforms.tEquirect.value=t;let a=new Kr(r,i),o=t.minFilter;return t.minFilter===1008&&(t.minFilter=d),new uo(1,10,this).update(e,a),t.minFilter=o,a.geometry.dispose(),a.material.dispose(),this}clear(e,t=!0,n=!0,r=!0){let i=e.getRenderTarget();for(let i=0;i<6;i++)e.setRenderTarget(this,i),e.clear(t,n,r);e.setRenderTarget(i)}};function as(e){let t=new WeakMap,n=new WeakMap,r=null;function i(e,t=!1){return e==null?null:t?o(e):a(e)}function a(n){if(n&&n.isTexture){let r=n.mapping;if(r===303||r===304)if(t.has(n)){let e=t.get(n).texture;return s(e,n.mapping)}else{let r=n.image;if(r&&r.height>0){let i=new is(r.height);return i.fromEquirectangularTexture(e,n),t.set(n,i),n.addEventListener(`dispose`,l),s(i.texture,n.mapping)}else return null}}return n}function o(t){if(t&&t.isTexture){let i=t.mapping,a=i===303||i===304,o=i===301||i===302;if(a||o){let i=n.get(t),s=i===void 0?0:i.texture.pmremVersion;if(t.isRenderTargetTexture&&t.pmremVersion!==s)return r===null&&(r=new Yo(e)),i=a?r.fromEquirectangular(t,i):r.fromCubemap(t,i),i.texture.pmremVersion=t.pmremVersion,n.set(t,i),i.texture;if(i!==void 0)return i.texture;{let s=t.image;return a&&s&&s.height>0||o&&s&&c(s)?(r===null&&(r=new Yo(e)),i=a?r.fromEquirectangular(t):r.fromCubemap(t),i.texture.pmremVersion=t.pmremVersion,n.set(t,i),t.addEventListener(`dispose`,u),i.texture):null}}}return t}function s(e,t){return t===303?e.mapping=301:t===304&&(e.mapping=302),e}function c(e){let t=0;for(let n=0;n<6;n++)e[n]!==void 0&&t++;return t===6}function l(e){let n=e.target;n.removeEventListener(`dispose`,l);let r=t.get(n);r!==void 0&&(t.delete(n),r.dispose())}function u(e){let t=e.target;t.removeEventListener(`dispose`,u);let r=n.get(t);r!==void 0&&(n.delete(t),r.dispose())}function d(){t=new WeakMap,n=new WeakMap,r!==null&&(r.dispose(),r=null)}return{get:i,dispose:d}}function os(e){let t={};function n(n){if(t[n]!==void 0)return t[n];let r=e.getExtension(n);return t[n]=r,r}return{has:function(e){return n(e)!==null},init:function(){n(`EXT_color_buffer_float`),n(`WEBGL_clip_cull_distance`),n(`OES_texture_float_linear`),n(`EXT_color_buffer_half_float`),n(`WEBGL_multisampled_render_to_texture`),n(`WEBGL_render_shared_exponent`)},get:function(e){let t=n(e);return t===null&&at(`WebGLRenderer: `+e+` extension not supported.`),t}}}function ss(e,t,n,r){let i={},a=new WeakMap;function o(e){let s=e.target;s.index!==null&&t.remove(s.index);for(let e in s.attributes)t.remove(s.attributes[e]);s.removeEventListener(`dispose`,o),delete i[s.id];let c=a.get(s);c&&(t.remove(c),a.delete(s)),r.releaseStatesOfGeometry(s),s.isInstancedBufferGeometry===!0&&delete s._maxInstanceCount,n.memory.geometries--}function s(e,t){return i[t.id]===!0?t:(t.addEventListener(`dispose`,o),i[t.id]=!0,n.memory.geometries++,t)}function c(n){let r=n.attributes;for(let n in r)t.update(r[n],e.ARRAY_BUFFER)}function l(e){let n=[],r=e.index,i=e.attributes.position,o=0;if(i===void 0)return;if(r!==null){let e=r.array;o=r.version;for(let t=0,r=e.length;t<r;t+=3){let r=e[t+0],i=e[t+1],a=e[t+2];n.push(r,i,i,a,a,r)}}else{let e=i.array;o=i.version;for(let t=0,r=e.length/3-1;t<r;t+=3){let e=t+0,r=t+1,i=t+2;n.push(e,r,r,i,i,e)}}let s=new(i.count>=65535?ur:lr)(n,1);s.version=o;let c=a.get(e);c&&t.remove(c),a.set(e,s)}function u(e){let t=a.get(e);if(t){let n=e.index;n!==null&&t.version<n.version&&l(e)}else l(e);return a.get(e)}return{get:s,update:c,getWireframeAttribute:u}}function cs(e,t,n){let r;function i(e){r=e}let a,o;function s(e){a=e.type,o=e.bytesPerElement}function c(t,i){e.drawElements(r,i,a,t*o),n.update(i,r,1)}function l(t,i,s){s!==0&&(e.drawElementsInstanced(r,i,a,t*o,s),n.update(i,r,s))}function u(e,i,o){if(o===0)return;t.get(`WEBGL_multi_draw`).multiDrawElementsWEBGL(r,i,0,a,e,0,o);let s=0;for(let e=0;e<o;e++)s+=i[e];n.update(s,r,1)}this.setMode=i,this.setIndex=s,this.render=c,this.renderInstances=l,this.renderMultiDraw=u}function ls(e){let t={geometries:0,textures:0},n={frame:0,calls:0,triangles:0,points:0,lines:0};function r(t,r,i){switch(n.calls++,r){case e.TRIANGLES:n.triangles+=t/3*i;break;case e.LINES:n.lines+=t/2*i;break;case e.LINE_STRIP:n.lines+=i*(t-1);break;case e.LINE_LOOP:n.lines+=i*t;break;case e.POINTS:n.points+=i*t;break;default:R(`WebGLInfo: Unknown draw mode:`,r);break}}function i(){n.calls=0,n.triangles=0,n.points=0,n.lines=0}return{memory:t,render:n,programs:null,autoReset:!0,reset:i,update:r}}function us(e,t,n){let r=new WeakMap,i=new Ft;function a(a,o,s){let c=a.morphTargetInfluences,l=o.morphAttributes.position||o.morphAttributes.normal||o.morphAttributes.color,u=l===void 0?0:l.length,d=r.get(o);if(d===void 0||d.count!==u){d!==void 0&&d.texture.dispose();let e=o.morphAttributes.position!==void 0,n=o.morphAttributes.normal!==void 0,a=o.morphAttributes.color!==void 0,s=o.morphAttributes.position||[],c=o.morphAttributes.normal||[],l=o.morphAttributes.color||[],p=0;e===!0&&(p=1),n===!0&&(p=2),a===!0&&(p=3);let m=o.attributes.position.count*p,h=1;m>t.maxTextureSize&&(h=Math.ceil(m/t.maxTextureSize),m=t.maxTextureSize);let g=new Float32Array(m*h*4*u),_=new Rt(g,m,h,u);_.type=b,_.needsUpdate=!0;let v=p*4;for(let t=0;t<u;t++){let r=s[t],o=c[t],u=l[t],d=m*h*4*t;for(let t=0;t<r.count;t++){let s=t*v;e===!0&&(i.fromBufferAttribute(r,t),g[d+s+0]=i.x,g[d+s+1]=i.y,g[d+s+2]=i.z,g[d+s+3]=0),n===!0&&(i.fromBufferAttribute(o,t),g[d+s+4]=i.x,g[d+s+5]=i.y,g[d+s+6]=i.z,g[d+s+7]=0),a===!0&&(i.fromBufferAttribute(u,t),g[d+s+8]=i.x,g[d+s+9]=i.y,g[d+s+10]=i.z,g[d+s+11]=u.itemSize===4?i.w:1)}}d={count:u,texture:_,size:new B(m,h)},r.set(o,d);function f(){_.dispose(),r.delete(o),o.removeEventListener(`dispose`,f)}o.addEventListener(`dispose`,f)}if(a.isInstancedMesh===!0&&a.morphTexture!==null)s.getUniforms().setValue(e,`morphTexture`,a.morphTexture,n);else{let t=0;for(let e=0;e<c.length;e++)t+=c[e];let n=o.morphTargetsRelative?1:1-t;s.getUniforms().setValue(e,`morphTargetBaseInfluence`,n),s.getUniforms().setValue(e,`morphTargetInfluences`,c)}s.getUniforms().setValue(e,`morphTargetsTexture`,d.texture,n),s.getUniforms().setValue(e,`morphTargetsTextureSize`,d.size)}return{update:a}}function ds(e,t,n,r,i){let a=new WeakMap;function o(r){let o=i.render.frame,s=r.geometry,l=t.get(r,s);if(a.get(l)!==o&&(t.update(l),a.set(l,o)),r.isInstancedMesh&&(r.hasEventListener(`dispose`,c)===!1&&r.addEventListener(`dispose`,c),a.get(r)!==o&&(n.update(r.instanceMatrix,e.ARRAY_BUFFER),r.instanceColor!==null&&n.update(r.instanceColor,e.ARRAY_BUFFER),a.set(r,o))),r.isSkinnedMesh){let e=r.skeleton;a.get(e)!==o&&(e.update(),a.set(e,o))}return l}function s(){a=new WeakMap}function c(e){let t=e.target;t.removeEventListener(`dispose`,c),r.releaseStatesOfObject(t),n.remove(t.instanceMatrix),t.instanceColor!==null&&n.remove(t.instanceColor)}return{update:o,dispose:s}}var fs={1:`LINEAR_TONE_MAPPING`,2:`REINHARD_TONE_MAPPING`,3:`CINEON_TONE_MAPPING`,4:`ACES_FILMIC_TONE_MAPPING`,6:`AGX_TONE_MAPPING`,7:`NEUTRAL_TONE_MAPPING`,5:`CUSTOM_TONE_MAPPING`};function ps(e,t,n,r,i,a){let o=new Lt(t,n,{type:e,depthBuffer:i,stencilBuffer:a,samples:r?4:0,depthTexture:i?new vi(t,n):void 0}),s=new Lt(t,n,{type:x,depthBuffer:!1,stencilBuffer:!1}),c=new Cr;c.setAttribute(`position`,new dr([-1,3,0,-1,-1,0,3,-1,0],3)),c.setAttribute(`uv`,new dr([0,2,0,0,2,0],2));let l=new ba({uniforms:{tDiffuse:{value:null}},vertexShader:`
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
			}`,depthTest:!1,depthWrite:!1}),u=new Kr(c,l),d=new io(-1,1,1,-1,0,1),f=null,p=null,m=!1,h,g=null,_=[],v=!1;this.setSize=function(e,t){o.setSize(e,t),s.setSize(e,t);for(let n=0;n<_.length;n++){let r=_[n];r.setSize&&r.setSize(e,t)}},this.setEffects=function(e){_=e,v=_.length>0&&_[0].isRenderPass===!0;let t=o.width,n=o.height;for(let e=0;e<_.length;e++){let r=_[e];r.setSize&&r.setSize(t,n)}},this.begin=function(e,t){if(m||e.toneMapping===0&&_.length===0)return!1;if(g=t,t!==null){let e=t.width,n=t.height;(o.width!==e||o.height!==n)&&this.setSize(e,n)}return v===!1&&e.setRenderTarget(o),h=e.toneMapping,e.toneMapping=0,!0},this.hasRenderPass=function(){return v},this.end=function(e,t){e.toneMapping=h,m=!0;let n=o,r=s;for(let i=0;i<_.length;i++){let a=_[i];if(a.enabled!==!1&&(a.render(e,r,n,t),a.needsSwap!==!1)){let e=n;n=r,r=e}}if(f!==e.outputColorSpace||p!==e.toneMapping){f=e.outputColorSpace,p=e.toneMapping,l.defines={},wt.getTransfer(f)===`srgb`&&(l.defines.SRGB_TRANSFER=``);let t=fs[p];t&&(l.defines[t]=``),l.needsUpdate=!0}l.uniforms.tDiffuse.value=n.texture,e.setRenderTarget(g),e.render(u,d),g=null,m=!1},this.isCompositing=function(){return m},this.dispose=function(){o.depthTexture&&o.depthTexture.dispose(),o.dispose(),s.dispose(),c.dispose(),l.dispose()}}var ms=new Pt,hs=new vi(1,1),gs=new Rt,_s=new zt,vs=new _i,ys=[],bs=[],xs=new Float32Array(16),Ss=new Float32Array(9),Cs=new Float32Array(4);function ws(e,t,n){let r=e[0];if(r<=0||r>0)return e;let i=t*n,a=ys[i];if(a===void 0&&(a=new Float32Array(i),ys[i]=a),t!==0){r.toArray(a,0);for(let r=1,i=0;r!==t;++r)i+=n,e[r].toArray(a,i)}return a}function Ts(e,t){if(e.length!==t.length)return!1;for(let n=0,r=e.length;n<r;n++)if(e[n]!==t[n])return!1;return!0}function Es(e,t){for(let n=0,r=t.length;n<r;n++)e[n]=t[n]}function Ds(e,t){let n=bs[t];n===void 0&&(n=new Int32Array(t),bs[t]=n);for(let r=0;r!==t;++r)n[r]=e.allocateTextureUnit();return n}function Os(e,t){let n=this.cache;n[0]!==t&&(e.uniform1f(this.addr,t),n[0]=t)}function ks(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2f(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(Ts(n,t))return;e.uniform2fv(this.addr,t),Es(n,t)}}function As(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3f(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else if(t.r!==void 0)(n[0]!==t.r||n[1]!==t.g||n[2]!==t.b)&&(e.uniform3f(this.addr,t.r,t.g,t.b),n[0]=t.r,n[1]=t.g,n[2]=t.b);else{if(Ts(n,t))return;e.uniform3fv(this.addr,t),Es(n,t)}}function js(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4f(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(Ts(n,t))return;e.uniform4fv(this.addr,t),Es(n,t)}}function Ms(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(Ts(n,t))return;e.uniformMatrix2fv(this.addr,!1,t),Es(n,t)}else{if(Ts(n,r))return;Cs.set(r),e.uniformMatrix2fv(this.addr,!1,Cs),Es(n,r)}}function Ns(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(Ts(n,t))return;e.uniformMatrix3fv(this.addr,!1,t),Es(n,t)}else{if(Ts(n,r))return;Ss.set(r),e.uniformMatrix3fv(this.addr,!1,Ss),Es(n,r)}}function Ps(e,t){let n=this.cache,r=t.elements;if(r===void 0){if(Ts(n,t))return;e.uniformMatrix4fv(this.addr,!1,t),Es(n,t)}else{if(Ts(n,r))return;xs.set(r),e.uniformMatrix4fv(this.addr,!1,xs),Es(n,r)}}function Fs(e,t){let n=this.cache;n[0]!==t&&(e.uniform1i(this.addr,t),n[0]=t)}function Is(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2i(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(Ts(n,t))return;e.uniform2iv(this.addr,t),Es(n,t)}}function Ls(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3i(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else{if(Ts(n,t))return;e.uniform3iv(this.addr,t),Es(n,t)}}function Rs(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4i(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(Ts(n,t))return;e.uniform4iv(this.addr,t),Es(n,t)}}function zs(e,t){let n=this.cache;n[0]!==t&&(e.uniform1ui(this.addr,t),n[0]=t)}function Bs(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y)&&(e.uniform2ui(this.addr,t.x,t.y),n[0]=t.x,n[1]=t.y);else{if(Ts(n,t))return;e.uniform2uiv(this.addr,t),Es(n,t)}}function Vs(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z)&&(e.uniform3ui(this.addr,t.x,t.y,t.z),n[0]=t.x,n[1]=t.y,n[2]=t.z);else{if(Ts(n,t))return;e.uniform3uiv(this.addr,t),Es(n,t)}}function Hs(e,t){let n=this.cache;if(t.x!==void 0)(n[0]!==t.x||n[1]!==t.y||n[2]!==t.z||n[3]!==t.w)&&(e.uniform4ui(this.addr,t.x,t.y,t.z,t.w),n[0]=t.x,n[1]=t.y,n[2]=t.z,n[3]=t.w);else{if(Ts(n,t))return;e.uniform4uiv(this.addr,t),Es(n,t)}}function Us(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i);let a;this.type===e.SAMPLER_2D_SHADOW?(hs.compareFunction=n.isReversedDepthBuffer()?518:515,a=hs):a=ms,n.setTexture2D(t||a,i)}function Ws(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTexture3D(t||_s,i)}function Gs(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTextureCube(t||vs,i)}function Ks(e,t,n){let r=this.cache,i=n.allocateTextureUnit();r[0]!==i&&(e.uniform1i(this.addr,i),r[0]=i),n.setTexture2DArray(t||gs,i)}function qs(e){switch(e){case 5126:return Os;case 35664:return ks;case 35665:return As;case 35666:return js;case 35674:return Ms;case 35675:return Ns;case 35676:return Ps;case 5124:case 35670:return Fs;case 35667:case 35671:return Is;case 35668:case 35672:return Ls;case 35669:case 35673:return Rs;case 5125:return zs;case 36294:return Bs;case 36295:return Vs;case 36296:return Hs;case 35678:case 36198:case 36298:case 36306:case 35682:return Us;case 35679:case 36299:case 36307:return Ws;case 35680:case 36300:case 36308:case 36293:return Gs;case 36289:case 36303:case 36311:case 36292:return Ks}}function Js(e,t){e.uniform1fv(this.addr,t)}function Ys(e,t){let n=ws(t,this.size,2);e.uniform2fv(this.addr,n)}function Xs(e,t){let n=ws(t,this.size,3);e.uniform3fv(this.addr,n)}function Zs(e,t){let n=ws(t,this.size,4);e.uniform4fv(this.addr,n)}function Qs(e,t){let n=ws(t,this.size,4);e.uniformMatrix2fv(this.addr,!1,n)}function $s(e,t){let n=ws(t,this.size,9);e.uniformMatrix3fv(this.addr,!1,n)}function ec(e,t){let n=ws(t,this.size,16);e.uniformMatrix4fv(this.addr,!1,n)}function tc(e,t){e.uniform1iv(this.addr,t)}function nc(e,t){e.uniform2iv(this.addr,t)}function rc(e,t){e.uniform3iv(this.addr,t)}function ic(e,t){e.uniform4iv(this.addr,t)}function ac(e,t){e.uniform1uiv(this.addr,t)}function oc(e,t){e.uniform2uiv(this.addr,t)}function sc(e,t){e.uniform3uiv(this.addr,t)}function cc(e,t){e.uniform4uiv(this.addr,t)}function lc(e,t,n){let r=this.cache,i=t.length,a=Ds(n,i);Ts(r,a)||(e.uniform1iv(this.addr,a),Es(r,a));let o;o=this.type===e.SAMPLER_2D_SHADOW?hs:ms;for(let e=0;e!==i;++e)n.setTexture2D(t[e]||o,a[e])}function uc(e,t,n){let r=this.cache,i=t.length,a=Ds(n,i);Ts(r,a)||(e.uniform1iv(this.addr,a),Es(r,a));for(let e=0;e!==i;++e)n.setTexture3D(t[e]||_s,a[e])}function dc(e,t,n){let r=this.cache,i=t.length,a=Ds(n,i);Ts(r,a)||(e.uniform1iv(this.addr,a),Es(r,a));for(let e=0;e!==i;++e)n.setTextureCube(t[e]||vs,a[e])}function fc(e,t,n){let r=this.cache,i=t.length,a=Ds(n,i);Ts(r,a)||(e.uniform1iv(this.addr,a),Es(r,a));for(let e=0;e!==i;++e)n.setTexture2DArray(t[e]||gs,a[e])}function pc(e){switch(e){case 5126:return Js;case 35664:return Ys;case 35665:return Xs;case 35666:return Zs;case 35674:return Qs;case 35675:return $s;case 35676:return ec;case 5124:case 35670:return tc;case 35667:case 35671:return nc;case 35668:case 35672:return rc;case 35669:case 35673:return ic;case 5125:return ac;case 36294:return oc;case 36295:return sc;case 36296:return cc;case 35678:case 36198:case 36298:case 36306:case 35682:return lc;case 35679:case 36299:case 36307:return uc;case 35680:case 36300:case 36308:case 36293:return dc;case 36289:case 36303:case 36311:case 36292:return fc}}var mc=class{constructor(e,t,n){this.id=e,this.addr=n,this.cache=[],this.type=t.type,this.setValue=qs(t.type)}},hc=class{constructor(e,t,n){this.id=e,this.addr=n,this.cache=[],this.type=t.type,this.size=t.size,this.setValue=pc(t.type)}},gc=class{constructor(e){this.id=e,this.seq=[],this.map={}}setValue(e,t,n){let r=this.seq;for(let i=0,a=r.length;i!==a;++i){let a=r[i];a.setValue(e,t[a.id],n)}}},_c=/(\w+)(\])?(\[|\.)?/g;function vc(e,t){e.seq.push(t),e.map[t.id]=t}function yc(e,t,n){let r=e.name,i=r.length;for(_c.lastIndex=0;;){let a=_c.exec(r),o=_c.lastIndex,s=a[1],c=a[2]===`]`,l=a[3];if(c&&(s|=0),l===void 0||l===`[`&&o+2===i){vc(n,l===void 0?new mc(s,e,t):new hc(s,e,t));break}else{let e=n.map[s];e===void 0&&(e=new gc(s),vc(n,e)),n=e}}}var bc=class{constructor(e,t){this.seq=[],this.map={};let n=e.getProgramParameter(t,e.ACTIVE_UNIFORMS);for(let r=0;r<n;++r){let n=e.getActiveUniform(t,r);yc(n,e.getUniformLocation(t,n.name),this)}let r=[],i=[];for(let t of this.seq)t.type===e.SAMPLER_2D_SHADOW||t.type===e.SAMPLER_CUBE_SHADOW||t.type===e.SAMPLER_2D_ARRAY_SHADOW?r.push(t):i.push(t);r.length>0&&(this.seq=r.concat(i))}setValue(e,t,n,r){let i=this.map[t];i!==void 0&&i.setValue(e,n,r)}setOptional(e,t,n){let r=t[n];r!==void 0&&this.setValue(e,n,r)}static upload(e,t,n,r){for(let i=0,a=t.length;i!==a;++i){let a=t[i],o=n[a.id];o.needsUpdate!==!1&&a.setValue(e,o.value,r)}}static seqWithValue(e,t){let n=[];for(let r=0,i=e.length;r!==i;++r){let i=e[r];i.id in t&&n.push(i)}return n}};function xc(e,t,n){let r=e.createShader(t);return e.shaderSource(r,n),e.compileShader(r),r}var Sc=37297,Cc=0;function wc(e,t){let n=e.split(`
`),r=[],i=Math.max(t-6,0),a=Math.min(t+6,n.length);for(let e=i;e<a;e++){let i=e+1;r.push(`${i===t?`>`:` `} ${i}: ${n[e]}`)}return r.join(`
`)}var Tc=new H;function Ec(e){wt._getMatrix(Tc,wt.workingColorSpace,e);let t=`mat3( ${Tc.elements.map(e=>e.toFixed(4))} )`;switch(wt.getTransfer(e)){case Ke:return[t,`LinearTransferOETF`];case qe:return[t,`sRGBTransferOETF`];default:return L(`WebGLProgram: Unsupported color space: `,e),[t,`LinearTransferOETF`]}}function Dc(e,t,n){let r=e.getShaderParameter(t,e.COMPILE_STATUS),i=(e.getShaderInfoLog(t)||``).trim();if(r&&i===``)return``;let a=/ERROR: 0:(\d+)/.exec(i);if(a){let r=parseInt(a[1]);return n.toUpperCase()+`

`+i+`

`+wc(e.getShaderSource(t),r)}else return i}function Oc(e,t){let n=Ec(t);return[`vec4 ${e}( vec4 value ) {`,`	return ${n[1]}( vec4( value.rgb * ${n[0]}, value.a ) );`,`}`].join(`
`)}var kc={1:`Linear`,2:`Reinhard`,3:`Cineon`,4:`ACESFilmic`,6:`AgX`,7:`Neutral`,5:`Custom`};function Ac(e,t){let n=kc[t];return n===void 0?(L(`WebGLProgram: Unsupported toneMapping:`,t),`vec3 `+e+`( vec3 color ) { return LinearToneMapping( color ); }`):`vec3 `+e+`( vec3 color ) { return `+n+`ToneMapping( color ); }`}var jc=new V;function Mc(){return wt.getLuminanceCoefficients(jc),[`float luminance( const in vec3 rgb ) {`,`	const vec3 weights = vec3( ${jc.x.toFixed(4)}, ${jc.y.toFixed(4)}, ${jc.z.toFixed(4)} );`,`	return dot( weights, rgb );`,`}`].join(`
`)}function Nc(e){return[e.extensionClipCullDistance?`#extension GL_ANGLE_clip_cull_distance : require`:``,e.extensionMultiDraw?`#extension GL_ANGLE_multi_draw : require`:``].filter(Ic).join(`
`)}function Pc(e){let t=[];for(let n in e){let r=e[n];r!==!1&&t.push(`#define `+n+` `+r)}return t.join(`
`)}function Fc(e,t){let n={},r=e.getProgramParameter(t,e.ACTIVE_ATTRIBUTES);for(let i=0;i<r;i++){let r=e.getActiveAttrib(t,i),a=r.name,o=1;r.type===e.FLOAT_MAT2&&(o=2),r.type===e.FLOAT_MAT3&&(o=3),r.type===e.FLOAT_MAT4&&(o=4),n[a]={type:r.type,location:e.getAttribLocation(t,a),locationSize:o}}return n}function Ic(e){return e!==``}function Lc(e,t){let n=t.numSpotLightShadows+t.numSpotLightMaps-t.numSpotLightShadowsWithMaps;return e.replace(/NUM_DIR_LIGHTS/g,t.numDirLights).replace(/NUM_SPOT_LIGHTS/g,t.numSpotLights).replace(/NUM_SPOT_LIGHT_MAPS/g,t.numSpotLightMaps).replace(/NUM_SPOT_LIGHT_COORDS/g,n).replace(/NUM_RECT_AREA_LIGHTS/g,t.numRectAreaLights).replace(/NUM_POINT_LIGHTS/g,t.numPointLights).replace(/NUM_HEMI_LIGHTS/g,t.numHemiLights).replace(/NUM_DIR_LIGHT_SHADOWS/g,t.numDirLightShadows).replace(/NUM_SPOT_LIGHT_SHADOWS_WITH_MAPS/g,t.numSpotLightShadowsWithMaps).replace(/NUM_SPOT_LIGHT_SHADOWS/g,t.numSpotLightShadows).replace(/NUM_POINT_LIGHT_SHADOWS/g,t.numPointLightShadows)}function Rc(e,t){return e.replace(/NUM_CLIPPING_PLANES/g,t.numClippingPlanes).replace(/UNION_CLIPPING_PLANES/g,t.numClippingPlanes-t.numClipIntersection)}var zc=/^[ \t]*#include +<([\w\d./]+)>/gm;function Bc(e){return e.replace(zc,Hc)}var Vc=new Map;function Hc(e,t){let n=G[t];if(n===void 0){let e=Vc.get(t);if(e!==void 0)n=G[e],L(`WebGLRenderer: Shader chunk "%s" has been deprecated. Use "%s" instead.`,t,e);else throw Error(`THREE.WebGLProgram: Can not resolve #include <`+t+`>`)}return Bc(n)}var Uc=/#pragma unroll_loop_start\s+for\s*\(\s*int\s+i\s*=\s*(\d+)\s*;\s*i\s*<\s*(\d+)\s*;\s*i\s*\+\+\s*\)\s*{([\s\S]+?)}\s+#pragma unroll_loop_end/g;function Wc(e){return e.replace(Uc,Gc)}function Gc(e,t,n,r){let i=``;for(let e=parseInt(t);e<parseInt(n);e++)i+=r.replace(/\[\s*i\s*\]/g,`[ `+e+` ]`).replace(/UNROLLED_LOOP_INDEX/g,e);return i}function Kc(e){let t=`precision ${e.precision} float;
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
#define LOW_PRECISION`),t}var qc={1:`SHADOWMAP_TYPE_PCF`,3:`SHADOWMAP_TYPE_VSM`};function Jc(e){return qc[e.shadowMapType]||`SHADOWMAP_TYPE_BASIC`}var Yc={301:`ENVMAP_TYPE_CUBE`,302:`ENVMAP_TYPE_CUBE`,306:`ENVMAP_TYPE_CUBE_UV`};function Xc(e){return e.envMap===!1?`ENVMAP_TYPE_CUBE`:Yc[e.envMapMode]||`ENVMAP_TYPE_CUBE`}var Zc={302:`ENVMAP_MODE_REFRACTION`};function Qc(e){return e.envMap===!1?`ENVMAP_MODE_REFLECTION`:Zc[e.envMapMode]||`ENVMAP_MODE_REFLECTION`}var $c={0:`ENVMAP_BLENDING_MULTIPLY`,1:`ENVMAP_BLENDING_MIX`,2:`ENVMAP_BLENDING_ADD`};function el(e){return e.envMap===!1?`ENVMAP_BLENDING_NONE`:$c[e.combine]||`ENVMAP_BLENDING_NONE`}function tl(e){let t=e.envMapCubeUVHeight;if(t===null)return null;let n=Math.log2(t)-2,r=1/t;return{texelWidth:1/(3*Math.max(2**n,112)),texelHeight:r,maxMip:n}}function nl(e,t,n,r){let i=e.getContext(),a=n.defines,o=n.vertexShader,s=n.fragmentShader,c=Jc(n),l=Xc(n),u=Qc(n),d=el(n),f=tl(n),p=Nc(n),m=Pc(a),h=i.createProgram(),g,_,v=n.glslVersion?`#version `+n.glslVersion+`
`:``;n.isRawShaderMaterial?(g=[`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m].filter(Ic).join(`
`),g.length>0&&(g+=`
`),_=[`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m].filter(Ic).join(`
`),_.length>0&&(_+=`
`)):(g=[Kc(n),`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m,n.extensionClipCullDistance?`#define USE_CLIP_DISTANCE`:``,n.batching?`#define USE_BATCHING`:``,n.batchingColor?`#define USE_BATCHING_COLOR`:``,n.instancing?`#define USE_INSTANCING`:``,n.instancingColor?`#define USE_INSTANCING_COLOR`:``,n.instancingMorph?`#define USE_INSTANCING_MORPH`:``,n.useFog&&n.fog?`#define USE_FOG`:``,n.useFog&&n.fogExp2?`#define FOG_EXP2`:``,n.map?`#define USE_MAP`:``,n.envMap?`#define USE_ENVMAP`:``,n.envMap?`#define `+u:``,n.lightMap?`#define USE_LIGHTMAP`:``,n.aoMap?`#define USE_AOMAP`:``,n.bumpMap?`#define USE_BUMPMAP`:``,n.normalMap?`#define USE_NORMALMAP`:``,n.normalMapObjectSpace?`#define USE_NORMALMAP_OBJECTSPACE`:``,n.normalMapTangentSpace?`#define USE_NORMALMAP_TANGENTSPACE`:``,n.displacementMap?`#define USE_DISPLACEMENTMAP`:``,n.emissiveMap?`#define USE_EMISSIVEMAP`:``,n.anisotropy?`#define USE_ANISOTROPY`:``,n.anisotropyMap?`#define USE_ANISOTROPYMAP`:``,n.clearcoatMap?`#define USE_CLEARCOATMAP`:``,n.clearcoatRoughnessMap?`#define USE_CLEARCOAT_ROUGHNESSMAP`:``,n.clearcoatNormalMap?`#define USE_CLEARCOAT_NORMALMAP`:``,n.iridescenceMap?`#define USE_IRIDESCENCEMAP`:``,n.iridescenceThicknessMap?`#define USE_IRIDESCENCE_THICKNESSMAP`:``,n.specularMap?`#define USE_SPECULARMAP`:``,n.specularColorMap?`#define USE_SPECULAR_COLORMAP`:``,n.specularIntensityMap?`#define USE_SPECULAR_INTENSITYMAP`:``,n.roughnessMap?`#define USE_ROUGHNESSMAP`:``,n.metalnessMap?`#define USE_METALNESSMAP`:``,n.alphaMap?`#define USE_ALPHAMAP`:``,n.alphaHash?`#define USE_ALPHAHASH`:``,n.transmission?`#define USE_TRANSMISSION`:``,n.transmissionMap?`#define USE_TRANSMISSIONMAP`:``,n.thicknessMap?`#define USE_THICKNESSMAP`:``,n.sheenColorMap?`#define USE_SHEEN_COLORMAP`:``,n.sheenRoughnessMap?`#define USE_SHEEN_ROUGHNESSMAP`:``,n.mapUv?`#define MAP_UV `+n.mapUv:``,n.alphaMapUv?`#define ALPHAMAP_UV `+n.alphaMapUv:``,n.lightMapUv?`#define LIGHTMAP_UV `+n.lightMapUv:``,n.aoMapUv?`#define AOMAP_UV `+n.aoMapUv:``,n.emissiveMapUv?`#define EMISSIVEMAP_UV `+n.emissiveMapUv:``,n.bumpMapUv?`#define BUMPMAP_UV `+n.bumpMapUv:``,n.normalMapUv?`#define NORMALMAP_UV `+n.normalMapUv:``,n.displacementMapUv?`#define DISPLACEMENTMAP_UV `+n.displacementMapUv:``,n.metalnessMapUv?`#define METALNESSMAP_UV `+n.metalnessMapUv:``,n.roughnessMapUv?`#define ROUGHNESSMAP_UV `+n.roughnessMapUv:``,n.anisotropyMapUv?`#define ANISOTROPYMAP_UV `+n.anisotropyMapUv:``,n.clearcoatMapUv?`#define CLEARCOATMAP_UV `+n.clearcoatMapUv:``,n.clearcoatNormalMapUv?`#define CLEARCOAT_NORMALMAP_UV `+n.clearcoatNormalMapUv:``,n.clearcoatRoughnessMapUv?`#define CLEARCOAT_ROUGHNESSMAP_UV `+n.clearcoatRoughnessMapUv:``,n.iridescenceMapUv?`#define IRIDESCENCEMAP_UV `+n.iridescenceMapUv:``,n.iridescenceThicknessMapUv?`#define IRIDESCENCE_THICKNESSMAP_UV `+n.iridescenceThicknessMapUv:``,n.sheenColorMapUv?`#define SHEEN_COLORMAP_UV `+n.sheenColorMapUv:``,n.sheenRoughnessMapUv?`#define SHEEN_ROUGHNESSMAP_UV `+n.sheenRoughnessMapUv:``,n.specularMapUv?`#define SPECULARMAP_UV `+n.specularMapUv:``,n.specularColorMapUv?`#define SPECULAR_COLORMAP_UV `+n.specularColorMapUv:``,n.specularIntensityMapUv?`#define SPECULAR_INTENSITYMAP_UV `+n.specularIntensityMapUv:``,n.transmissionMapUv?`#define TRANSMISSIONMAP_UV `+n.transmissionMapUv:``,n.thicknessMapUv?`#define THICKNESSMAP_UV `+n.thicknessMapUv:``,n.vertexTangents&&n.flatShading===!1?`#define USE_TANGENT`:``,n.vertexNormals?`#define HAS_NORMAL`:``,n.vertexColors?`#define USE_COLOR`:``,n.vertexAlphas?`#define USE_COLOR_ALPHA`:``,n.vertexUv1s?`#define USE_UV1`:``,n.vertexUv2s?`#define USE_UV2`:``,n.vertexUv3s?`#define USE_UV3`:``,n.pointsUvs?`#define USE_POINTS_UV`:``,n.flatShading?`#define FLAT_SHADED`:``,n.skinning?`#define USE_SKINNING`:``,n.morphTargets?`#define USE_MORPHTARGETS`:``,n.morphNormals&&n.flatShading===!1?`#define USE_MORPHNORMALS`:``,n.morphColors?`#define USE_MORPHCOLORS`:``,n.morphTargetsCount>0?`#define MORPHTARGETS_TEXTURE_STRIDE `+n.morphTextureStride:``,n.morphTargetsCount>0?`#define MORPHTARGETS_COUNT `+n.morphTargetsCount:``,n.doubleSided?`#define DOUBLE_SIDED`:``,n.flipSided?`#define FLIP_SIDED`:``,n.shadowMapEnabled?`#define USE_SHADOWMAP`:``,n.shadowMapEnabled?`#define `+c:``,n.sizeAttenuation?`#define USE_SIZEATTENUATION`:``,n.numLightProbes>0?`#define USE_LIGHT_PROBES`:``,n.logarithmicDepthBuffer?`#define USE_LOGARITHMIC_DEPTH_BUFFER`:``,n.reversedDepthBuffer?`#define USE_REVERSED_DEPTH_BUFFER`:``,`uniform mat4 modelMatrix;`,`uniform mat4 modelViewMatrix;`,`uniform mat4 projectionMatrix;`,`uniform mat4 viewMatrix;`,`uniform mat3 normalMatrix;`,`uniform vec3 cameraPosition;`,`uniform bool isOrthographic;`,`#ifdef USE_INSTANCING`,`	attribute mat4 instanceMatrix;`,`#endif`,`#ifdef USE_INSTANCING_COLOR`,`	attribute vec3 instanceColor;`,`#endif`,`#ifdef USE_INSTANCING_MORPH`,`	uniform sampler2D morphTexture;`,`#endif`,`attribute vec3 position;`,`attribute vec3 normal;`,`attribute vec2 uv;`,`#ifdef USE_UV1`,`	attribute vec2 uv1;`,`#endif`,`#ifdef USE_UV2`,`	attribute vec2 uv2;`,`#endif`,`#ifdef USE_UV3`,`	attribute vec2 uv3;`,`#endif`,`#ifdef USE_TANGENT`,`	attribute vec4 tangent;`,`#endif`,`#if defined( USE_COLOR_ALPHA )`,`	attribute vec4 color;`,`#elif defined( USE_COLOR )`,`	attribute vec3 color;`,`#endif`,`#ifdef USE_SKINNING`,`	attribute vec4 skinIndex;`,`	attribute vec4 skinWeight;`,`#endif`,`
`].filter(Ic).join(`
`),_=[Kc(n),`#define SHADER_TYPE `+n.shaderType,`#define SHADER_NAME `+n.shaderName,m,n.useFog&&n.fog?`#define USE_FOG`:``,n.useFog&&n.fogExp2?`#define FOG_EXP2`:``,n.alphaToCoverage?`#define ALPHA_TO_COVERAGE`:``,n.map?`#define USE_MAP`:``,n.matcap?`#define USE_MATCAP`:``,n.envMap?`#define USE_ENVMAP`:``,n.envMap?`#define `+l:``,n.envMap?`#define `+u:``,n.envMap?`#define `+d:``,f?`#define CUBEUV_TEXEL_WIDTH `+f.texelWidth:``,f?`#define CUBEUV_TEXEL_HEIGHT `+f.texelHeight:``,f?`#define CUBEUV_MAX_MIP `+f.maxMip+`.0`:``,n.lightMap?`#define USE_LIGHTMAP`:``,n.aoMap?`#define USE_AOMAP`:``,n.bumpMap?`#define USE_BUMPMAP`:``,n.normalMap?`#define USE_NORMALMAP`:``,n.normalMapObjectSpace?`#define USE_NORMALMAP_OBJECTSPACE`:``,n.normalMapTangentSpace?`#define USE_NORMALMAP_TANGENTSPACE`:``,n.packedNormalMap?`#define USE_PACKED_NORMALMAP`:``,n.emissiveMap?`#define USE_EMISSIVEMAP`:``,n.anisotropy?`#define USE_ANISOTROPY`:``,n.anisotropyMap?`#define USE_ANISOTROPYMAP`:``,n.clearcoat?`#define USE_CLEARCOAT`:``,n.clearcoatMap?`#define USE_CLEARCOATMAP`:``,n.clearcoatRoughnessMap?`#define USE_CLEARCOAT_ROUGHNESSMAP`:``,n.clearcoatNormalMap?`#define USE_CLEARCOAT_NORMALMAP`:``,n.dispersion?`#define USE_DISPERSION`:``,n.iridescence?`#define USE_IRIDESCENCE`:``,n.iridescenceMap?`#define USE_IRIDESCENCEMAP`:``,n.iridescenceThicknessMap?`#define USE_IRIDESCENCE_THICKNESSMAP`:``,n.specularMap?`#define USE_SPECULARMAP`:``,n.specularColorMap?`#define USE_SPECULAR_COLORMAP`:``,n.specularIntensityMap?`#define USE_SPECULAR_INTENSITYMAP`:``,n.roughnessMap?`#define USE_ROUGHNESSMAP`:``,n.metalnessMap?`#define USE_METALNESSMAP`:``,n.alphaMap?`#define USE_ALPHAMAP`:``,n.alphaTest?`#define USE_ALPHATEST`:``,n.alphaHash?`#define USE_ALPHAHASH`:``,n.sheen?`#define USE_SHEEN`:``,n.sheenColorMap?`#define USE_SHEEN_COLORMAP`:``,n.sheenRoughnessMap?`#define USE_SHEEN_ROUGHNESSMAP`:``,n.transmission?`#define USE_TRANSMISSION`:``,n.transmissionMap?`#define USE_TRANSMISSIONMAP`:``,n.thicknessMap?`#define USE_THICKNESSMAP`:``,n.vertexTangents&&n.flatShading===!1?`#define USE_TANGENT`:``,n.vertexColors||n.instancingColor?`#define USE_COLOR`:``,n.vertexAlphas||n.batchingColor?`#define USE_COLOR_ALPHA`:``,n.vertexUv1s?`#define USE_UV1`:``,n.vertexUv2s?`#define USE_UV2`:``,n.vertexUv3s?`#define USE_UV3`:``,n.pointsUvs?`#define USE_POINTS_UV`:``,n.gradientMap?`#define USE_GRADIENTMAP`:``,n.flatShading?`#define FLAT_SHADED`:``,n.doubleSided?`#define DOUBLE_SIDED`:``,n.flipSided?`#define FLIP_SIDED`:``,n.shadowMapEnabled?`#define USE_SHADOWMAP`:``,n.shadowMapEnabled?`#define `+c:``,n.premultipliedAlpha?`#define PREMULTIPLIED_ALPHA`:``,n.numLightProbes>0?`#define USE_LIGHT_PROBES`:``,n.numLightProbeGrids>0?`#define USE_LIGHT_PROBES_GRID`:``,n.decodeVideoTexture?`#define DECODE_VIDEO_TEXTURE`:``,n.decodeVideoTextureEmissive?`#define DECODE_VIDEO_TEXTURE_EMISSIVE`:``,n.logarithmicDepthBuffer?`#define USE_LOGARITHMIC_DEPTH_BUFFER`:``,n.reversedDepthBuffer?`#define USE_REVERSED_DEPTH_BUFFER`:``,`uniform mat4 viewMatrix;`,`uniform vec3 cameraPosition;`,`uniform bool isOrthographic;`,n.toneMapping===0?``:`#define TONE_MAPPING`,n.toneMapping===0?``:G.tonemapping_pars_fragment,n.toneMapping===0?``:Ac(`toneMapping`,n.toneMapping),n.dithering?`#define DITHERING`:``,n.opaque?`#define OPAQUE`:``,G.colorspace_pars_fragment,Oc(`linearToOutputTexel`,n.outputColorSpace),Mc(),n.useDepthPacking?`#define DEPTH_PACKING `+n.depthPacking:``,`
`].filter(Ic).join(`
`)),o=Bc(o),o=Lc(o,n),o=Rc(o,n),s=Bc(s),s=Lc(s,n),s=Rc(s,n),o=Wc(o),s=Wc(s),n.isRawShaderMaterial!==!0&&(v=`#version 300 es
`,g=[p,`#define attribute in`,`#define varying out`,`#define texture2D texture`].join(`
`)+`
`+g,_=[`#define varying in`,n.glslVersion===`300 es`?``:`layout(location = 0) out highp vec4 pc_fragColor;`,n.glslVersion===`300 es`?``:`#define gl_FragColor pc_fragColor`,`#define gl_FragDepthEXT gl_FragDepth`,`#define texture2D texture`,`#define textureCube texture`,`#define texture2DProj textureProj`,`#define texture2DLodEXT textureLod`,`#define texture2DProjLodEXT textureProjLod`,`#define textureCubeLodEXT textureLod`,`#define texture2DGradEXT textureGrad`,`#define texture2DProjGradEXT textureProjGrad`,`#define textureCubeGradEXT textureGrad`].join(`
`)+`
`+_);let y=v+g+o,b=v+_+s,x=xc(i,i.VERTEX_SHADER,y),S=xc(i,i.FRAGMENT_SHADER,b);i.attachShader(h,x),i.attachShader(h,S),n.index0AttributeName===void 0?n.hasPositionAttribute===!0&&i.bindAttribLocation(h,0,`position`):i.bindAttribLocation(h,0,n.index0AttributeName),i.linkProgram(h);function C(t){if(e.debug.checkShaderErrors){let n=i.getProgramInfoLog(h)||``,r=i.getShaderInfoLog(x)||``,a=i.getShaderInfoLog(S)||``,o=n.trim(),s=r.trim(),c=a.trim(),l=!0,u=!0;if(i.getProgramParameter(h,i.LINK_STATUS)===!1)if(l=!1,typeof e.debug.onShaderError==`function`)e.debug.onShaderError(i,h,x,S);else{let e=Dc(i,x,`vertex`),n=Dc(i,S,`fragment`);R(`WebGLProgram: Shader Error `+i.getError()+` - VALIDATE_STATUS `+i.getProgramParameter(h,i.VALIDATE_STATUS)+`

Material Name: `+t.name+`
Material Type: `+t.type+`

Program Info Log: `+o+`
`+e+`
`+n)}else o===``?(s===``||c===``)&&(u=!1):L(`WebGLProgram: Program Info Log:`,o);u&&(t.diagnostics={runnable:l,programLog:o,vertexShader:{log:s,prefix:g},fragmentShader:{log:c,prefix:_}})}i.deleteShader(x),i.deleteShader(S),w=new bc(i,h),T=Fc(i,h)}let w;this.getUniforms=function(){return w===void 0&&C(this),w};let T;this.getAttributes=function(){return T===void 0&&C(this),T};let E=n.rendererExtensionParallelShaderCompile===!1;return this.isReady=function(){return E===!1&&(E=i.getProgramParameter(h,Sc)),E},this.destroy=function(){r.releaseStatesOfProgram(this),i.deleteProgram(h),this.program=void 0},this.type=n.shaderType,this.name=n.shaderName,this.id=Cc++,this.cacheKey=t,this.usedTimes=1,this.program=h,this.vertexShader=x,this.fragmentShader=S,this}var rl=0,il=class{constructor(){this.shaderCache=new Map,this.materialCache=new Map}update(e,t,n){let r=this._getShaderCacheForMaterial(e);return r.has(t)===!1&&(r.add(t),t.usedTimes++),r.has(n)===!1&&(r.add(n),n.usedTimes++),this}remove(e){let t=this.materialCache.get(e);for(let e of t)e.usedTimes--,e.usedTimes===0&&this.shaderCache.delete(e.code);return this.materialCache.delete(e),this}getVertexShaderStage(e){return this._getShaderStage(e.vertexShader)}getFragmentShaderStage(e){return this._getShaderStage(e.fragmentShader)}dispose(){this.shaderCache.clear(),this.materialCache.clear()}_getShaderCacheForMaterial(e){let t=this.materialCache,n=t.get(e);return n===void 0&&(n=new Set,t.set(e,n)),n}_getShaderStage(e){let t=this.shaderCache,n=t.get(e);return n===void 0&&(n=new al(e),t.set(e,n)),n}},al=class{constructor(e){this.id=rl++,this.code=e,this.usedTimes=0}};function ol(e){return e===1030||e===37490||e===36285}function sl(e,t,n,r,i,a){let o=new Xt,s=new il,c=new Set,l=[],u=new Map,d=r.logarithmicDepthBuffer,f=r.precision,p={MeshDepthMaterial:`depth`,MeshDistanceMaterial:`distance`,MeshNormalMaterial:`normal`,MeshBasicMaterial:`basic`,MeshLambertMaterial:`lambert`,MeshPhongMaterial:`phong`,MeshToonMaterial:`toon`,MeshStandardMaterial:`physical`,MeshPhysicalMaterial:`physical`,MeshMatcapMaterial:`matcap`,LineBasicMaterial:`basic`,LineDashedMaterial:`dashed`,PointsMaterial:`points`,ShadowMaterial:`shadow`,SpriteMaterial:`sprite`};function m(e){return c.add(e),e===0?`uv`:`uv${e}`}function h(i,o,l,u,h,g){let _=u.fog,v=h.geometry,y=i.isMeshStandardMaterial||i.isMeshLambertMaterial||i.isMeshPhongMaterial?u.environment:null,b=i.isMeshStandardMaterial||i.isMeshLambertMaterial&&!i.envMap||i.isMeshPhongMaterial&&!i.envMap,x=t.get(i.envMap||y,b),S=x&&x.mapping===306?x.image.height:null,C=p[i.type];i.precision!==null&&(f=r.getMaxPrecision(i.precision),f!==i.precision&&L(`WebGLProgram.getParameters:`,i.precision,`not supported, using`,f,`instead.`));let w=v.morphAttributes.position||v.morphAttributes.normal||v.morphAttributes.color,T=w===void 0?0:w.length,E=0;v.morphAttributes.position!==void 0&&(E=1),v.morphAttributes.normal!==void 0&&(E=2),v.morphAttributes.color!==void 0&&(E=3);let D,O,k,A;if(C){let e=ko[C];D=e.vertexShader,O=e.fragmentShader}else{D=i.vertexShader,O=i.fragmentShader;let e=s.getVertexShaderStage(i),t=s.getFragmentShaderStage(i);s.update(i,e,t),k=e.id,A=t.id}let ee=e.getRenderTarget(),te=e.state.buffers.depth.getReversed(),j=h.isInstancedMesh===!0,M=h.isBatchedMesh===!0,ne=!!i.map,re=!!i.matcap,ie=!!x,ae=!!i.aoMap,oe=!!i.lightMap,se=!!i.bumpMap&&i.wireframe===!1,ce=!!i.normalMap,le=!!i.displacementMap,ue=!!i.emissiveMap,N=!!i.metalnessMap,de=!!i.roughnessMap,fe=i.anisotropy>0,pe=i.clearcoat>0,me=i.dispersion>0,he=i.iridescence>0,ge=i.sheen>0,_e=i.transmission>0,ve=fe&&!!i.anisotropyMap,ye=pe&&!!i.clearcoatMap,be=pe&&!!i.clearcoatNormalMap,xe=pe&&!!i.clearcoatRoughnessMap,Se=he&&!!i.iridescenceMap,Ce=he&&!!i.iridescenceThicknessMap,we=ge&&!!i.sheenColorMap,Te=ge&&!!i.sheenRoughnessMap,Ee=!!i.specularMap,De=!!i.specularColorMap,Oe=!!i.specularIntensityMap,ke=_e&&!!i.transmissionMap,Ae=_e&&!!i.thicknessMap,je=!!i.gradientMap,Me=!!i.alphaMap,Ne=i.alphaTest>0,Pe=!!i.alphaHash,P=!!i.extensions,Fe=0;i.toneMapped&&(ee===null||ee.isXRRenderTarget===!0)&&(Fe=e.toneMapping);let Ie={shaderID:C,shaderType:i.type,shaderName:i.name,vertexShader:D,fragmentShader:O,defines:i.defines,customVertexShaderID:k,customFragmentShaderID:A,isRawShaderMaterial:i.isRawShaderMaterial===!0,glslVersion:i.glslVersion,precision:f,batching:M,batchingColor:M&&h._colorsTexture!==null,instancing:j,instancingColor:j&&h.instanceColor!==null,instancingMorph:j&&h.morphTexture!==null,outputColorSpace:ee===null?e.outputColorSpace:ee.isXRRenderTarget===!0?ee.texture.colorSpace:wt.workingColorSpace,alphaToCoverage:!!i.alphaToCoverage,map:ne,matcap:re,envMap:ie,envMapMode:ie&&x.mapping,envMapCubeUVHeight:S,aoMap:ae,lightMap:oe,bumpMap:se,normalMap:ce,displacementMap:le,emissiveMap:ue,normalMapObjectSpace:ce&&i.normalMapType===1,normalMapTangentSpace:ce&&i.normalMapType===0,packedNormalMap:ce&&i.normalMapType===0&&ol(i.normalMap.format),metalnessMap:N,roughnessMap:de,anisotropy:fe,anisotropyMap:ve,clearcoat:pe,clearcoatMap:ye,clearcoatNormalMap:be,clearcoatRoughnessMap:xe,dispersion:me,iridescence:he,iridescenceMap:Se,iridescenceThicknessMap:Ce,sheen:ge,sheenColorMap:we,sheenRoughnessMap:Te,specularMap:Ee,specularColorMap:De,specularIntensityMap:Oe,transmission:_e,transmissionMap:ke,thicknessMap:Ae,gradientMap:je,opaque:i.transparent===!1&&i.blending===1&&i.alphaToCoverage===!1,alphaMap:Me,alphaTest:Ne,alphaHash:Pe,combine:i.combine,mapUv:ne&&m(i.map.channel),aoMapUv:ae&&m(i.aoMap.channel),lightMapUv:oe&&m(i.lightMap.channel),bumpMapUv:se&&m(i.bumpMap.channel),normalMapUv:ce&&m(i.normalMap.channel),displacementMapUv:le&&m(i.displacementMap.channel),emissiveMapUv:ue&&m(i.emissiveMap.channel),metalnessMapUv:N&&m(i.metalnessMap.channel),roughnessMapUv:de&&m(i.roughnessMap.channel),anisotropyMapUv:ve&&m(i.anisotropyMap.channel),clearcoatMapUv:ye&&m(i.clearcoatMap.channel),clearcoatNormalMapUv:be&&m(i.clearcoatNormalMap.channel),clearcoatRoughnessMapUv:xe&&m(i.clearcoatRoughnessMap.channel),iridescenceMapUv:Se&&m(i.iridescenceMap.channel),iridescenceThicknessMapUv:Ce&&m(i.iridescenceThicknessMap.channel),sheenColorMapUv:we&&m(i.sheenColorMap.channel),sheenRoughnessMapUv:Te&&m(i.sheenRoughnessMap.channel),specularMapUv:Ee&&m(i.specularMap.channel),specularColorMapUv:De&&m(i.specularColorMap.channel),specularIntensityMapUv:Oe&&m(i.specularIntensityMap.channel),transmissionMapUv:ke&&m(i.transmissionMap.channel),thicknessMapUv:Ae&&m(i.thicknessMap.channel),alphaMapUv:Me&&m(i.alphaMap.channel),vertexTangents:!!v.attributes.tangent&&(ce||fe),vertexNormals:!!v.attributes.normal,vertexColors:i.vertexColors,vertexAlphas:i.vertexColors===!0&&!!v.attributes.color&&v.attributes.color.itemSize===4,pointsUvs:h.isPoints===!0&&!!v.attributes.uv&&(ne||Me),fog:!!_,useFog:i.fog===!0,fogExp2:!!_&&_.isFogExp2,flatShading:i.wireframe===!1&&(i.flatShading===!0||v.attributes.normal===void 0&&ce===!1&&(i.isMeshLambertMaterial||i.isMeshPhongMaterial||i.isMeshStandardMaterial||i.isMeshPhysicalMaterial)),sizeAttenuation:i.sizeAttenuation===!0,logarithmicDepthBuffer:d,reversedDepthBuffer:te,skinning:h.isSkinnedMesh===!0,hasPositionAttribute:v.attributes.position!==void 0,morphTargets:v.morphAttributes.position!==void 0,morphNormals:v.morphAttributes.normal!==void 0,morphColors:v.morphAttributes.color!==void 0,morphTargetsCount:T,morphTextureStride:E,numDirLights:o.directional.length,numPointLights:o.point.length,numSpotLights:o.spot.length,numSpotLightMaps:o.spotLightMap.length,numRectAreaLights:o.rectArea.length,numHemiLights:o.hemi.length,numDirLightShadows:o.directionalShadowMap.length,numPointLightShadows:o.pointShadowMap.length,numSpotLightShadows:o.spotShadowMap.length,numSpotLightShadowsWithMaps:o.numSpotLightShadowsWithMaps,numLightProbes:o.numLightProbes,numLightProbeGrids:g.length,numClippingPlanes:a.numPlanes,numClipIntersection:a.numIntersection,dithering:i.dithering,shadowMapEnabled:e.shadowMap.enabled&&l.length>0,shadowMapType:e.shadowMap.type,toneMapping:Fe,decodeVideoTexture:ne&&i.map.isVideoTexture===!0&&wt.getTransfer(i.map.colorSpace)===`srgb`,decodeVideoTextureEmissive:ue&&i.emissiveMap.isVideoTexture===!0&&wt.getTransfer(i.emissiveMap.colorSpace)===`srgb`,premultipliedAlpha:i.premultipliedAlpha,doubleSided:i.side===2,flipSided:i.side===1,useDepthPacking:i.depthPacking>=0,depthPacking:i.depthPacking||0,index0AttributeName:i.index0AttributeName,extensionClipCullDistance:P&&i.extensions.clipCullDistance===!0&&n.has(`WEBGL_clip_cull_distance`),extensionMultiDraw:(P&&i.extensions.multiDraw===!0||M)&&n.has(`WEBGL_multi_draw`),rendererExtensionParallelShaderCompile:n.has(`KHR_parallel_shader_compile`),customProgramCacheKey:i.customProgramCacheKey()};return Ie.vertexUv1s=c.has(1),Ie.vertexUv2s=c.has(2),Ie.vertexUv3s=c.has(3),c.clear(),Ie}function g(t){let n=[];if(t.shaderID?n.push(t.shaderID):(n.push(t.customVertexShaderID),n.push(t.customFragmentShaderID)),t.defines!==void 0)for(let e in t.defines)n.push(e),n.push(t.defines[e]);return t.isRawShaderMaterial===!1&&(_(n,t),v(n,t),n.push(e.outputColorSpace)),n.push(t.customProgramCacheKey),n.join()}function _(e,t){e.push(t.precision),e.push(t.outputColorSpace),e.push(t.envMapMode),e.push(t.envMapCubeUVHeight),e.push(t.mapUv),e.push(t.alphaMapUv),e.push(t.lightMapUv),e.push(t.aoMapUv),e.push(t.bumpMapUv),e.push(t.normalMapUv),e.push(t.displacementMapUv),e.push(t.emissiveMapUv),e.push(t.metalnessMapUv),e.push(t.roughnessMapUv),e.push(t.anisotropyMapUv),e.push(t.clearcoatMapUv),e.push(t.clearcoatNormalMapUv),e.push(t.clearcoatRoughnessMapUv),e.push(t.iridescenceMapUv),e.push(t.iridescenceThicknessMapUv),e.push(t.sheenColorMapUv),e.push(t.sheenRoughnessMapUv),e.push(t.specularMapUv),e.push(t.specularColorMapUv),e.push(t.specularIntensityMapUv),e.push(t.transmissionMapUv),e.push(t.thicknessMapUv),e.push(t.combine),e.push(t.fogExp2),e.push(t.sizeAttenuation),e.push(t.morphTargetsCount),e.push(t.morphAttributeCount),e.push(t.numDirLights),e.push(t.numPointLights),e.push(t.numSpotLights),e.push(t.numSpotLightMaps),e.push(t.numHemiLights),e.push(t.numRectAreaLights),e.push(t.numDirLightShadows),e.push(t.numPointLightShadows),e.push(t.numSpotLightShadows),e.push(t.numSpotLightShadowsWithMaps),e.push(t.numLightProbes),e.push(t.shadowMapType),e.push(t.toneMapping),e.push(t.numClippingPlanes),e.push(t.numClipIntersection),e.push(t.depthPacking)}function v(e,t){o.disableAll(),t.instancing&&o.enable(0),t.instancingColor&&o.enable(1),t.instancingMorph&&o.enable(2),t.matcap&&o.enable(3),t.envMap&&o.enable(4),t.normalMapObjectSpace&&o.enable(5),t.normalMapTangentSpace&&o.enable(6),t.clearcoat&&o.enable(7),t.iridescence&&o.enable(8),t.alphaTest&&o.enable(9),t.vertexColors&&o.enable(10),t.vertexAlphas&&o.enable(11),t.vertexUv1s&&o.enable(12),t.vertexUv2s&&o.enable(13),t.vertexUv3s&&o.enable(14),t.vertexTangents&&o.enable(15),t.anisotropy&&o.enable(16),t.alphaHash&&o.enable(17),t.batching&&o.enable(18),t.dispersion&&o.enable(19),t.batchingColor&&o.enable(20),t.gradientMap&&o.enable(21),t.packedNormalMap&&o.enable(22),t.vertexNormals&&o.enable(23),e.push(o.mask),o.disableAll(),t.fog&&o.enable(0),t.useFog&&o.enable(1),t.flatShading&&o.enable(2),t.logarithmicDepthBuffer&&o.enable(3),t.reversedDepthBuffer&&o.enable(4),t.skinning&&o.enable(5),t.morphTargets&&o.enable(6),t.morphNormals&&o.enable(7),t.morphColors&&o.enable(8),t.premultipliedAlpha&&o.enable(9),t.shadowMapEnabled&&o.enable(10),t.doubleSided&&o.enable(11),t.flipSided&&o.enable(12),t.useDepthPacking&&o.enable(13),t.dithering&&o.enable(14),t.transmission&&o.enable(15),t.sheen&&o.enable(16),t.opaque&&o.enable(17),t.pointsUvs&&o.enable(18),t.decodeVideoTexture&&o.enable(19),t.decodeVideoTextureEmissive&&o.enable(20),t.alphaToCoverage&&o.enable(21),t.numLightProbeGrids>0&&o.enable(22),t.hasPositionAttribute&&o.enable(23),e.push(o.mask)}function y(e){let t=p[e.type],n;if(t){let e=ko[t];n=ga.clone(e.uniforms)}else n=e.uniforms;return n}function b(t,n){let r=u.get(n);return r===void 0?(r=new nl(e,n,t,i),l.push(r),u.set(n,r)):++r.usedTimes,r}function x(e){if(--e.usedTimes===0){let t=l.indexOf(e);l[t]=l[l.length-1],l.pop(),u.delete(e.cacheKey),e.destroy()}}function S(e){s.remove(e)}function C(){s.dispose()}return{getParameters:h,getProgramCacheKey:g,getUniforms:y,acquireProgram:b,releaseProgram:x,releaseShaderCache:S,programs:l,dispose:C}}function cl(){let e=new WeakMap;function t(t){return e.has(t)}function n(t){let n=e.get(t);return n===void 0&&(n={},e.set(t,n)),n}function r(t){e.delete(t)}function i(t,n,r){e.get(t)[n]=r}function a(){e=new WeakMap}return{has:t,get:n,remove:r,update:i,dispose:a}}function ll(e,t){return e.groupOrder===t.groupOrder?e.renderOrder===t.renderOrder?e.material.id===t.material.id?e.materialVariant===t.materialVariant?e.z===t.z?e.id-t.id:e.z-t.z:e.materialVariant-t.materialVariant:e.material.id-t.material.id:e.renderOrder-t.renderOrder:e.groupOrder-t.groupOrder}function ul(e,t){return e.groupOrder===t.groupOrder?e.renderOrder===t.renderOrder?e.z===t.z?e.id-t.id:t.z-e.z:e.renderOrder-t.renderOrder:e.groupOrder-t.groupOrder}function dl(){let e=[],t=0,n=[],r=[],i=[];function a(){t=0,n.length=0,r.length=0,i.length=0}function o(e){let t=0;return e.isInstancedMesh&&(t+=2),e.isSkinnedMesh&&(t+=1),t}function s(n,r,i,a,s,c){let l=e[t];return l===void 0?(l={id:n.id,object:n,geometry:r,material:i,materialVariant:o(n),groupOrder:a,renderOrder:n.renderOrder,z:s,group:c},e[t]=l):(l.id=n.id,l.object=n,l.geometry=r,l.material=i,l.materialVariant=o(n),l.groupOrder=a,l.renderOrder=n.renderOrder,l.z=s,l.group=c),t++,l}function c(e,t,a,o,c,l){let u=s(e,t,a,o,c,l);a.transmission>0?r.push(u):a.transparent===!0?i.push(u):n.push(u)}function l(e,t,a,o,c,l){let u=s(e,t,a,o,c,l);a.transmission>0?r.unshift(u):a.transparent===!0?i.unshift(u):n.unshift(u)}function u(e,t,a){n.length>1&&n.sort(e||ll),r.length>1&&r.sort(t||ul),i.length>1&&i.sort(t||ul),a&&(n.reverse(),r.reverse(),i.reverse())}function d(){for(let n=t,r=e.length;n<r;n++){let t=e[n];if(t.id===null)break;t.id=null,t.object=null,t.geometry=null,t.material=null,t.group=null}}return{opaque:n,transmissive:r,transparent:i,init:a,push:c,unshift:l,finish:d,sort:u}}function fl(){let e=new WeakMap;function t(t,n){let r=e.get(t),i;return r===void 0?(i=new dl,e.set(t,[i])):n>=r.length?(i=new dl,r.push(i)):i=r[n],i}function n(){e=new WeakMap}return{get:t,dispose:n}}function pl(){let e={};return{get:function(t){if(e[t.id]!==void 0)return e[t.id];let n;switch(t.type){case`DirectionalLight`:n={direction:new V,color:new W};break;case`SpotLight`:n={position:new V,direction:new V,color:new W,distance:0,coneCos:0,penumbraCos:0,decay:0};break;case`PointLight`:n={position:new V,color:new W,distance:0,decay:0};break;case`HemisphereLight`:n={direction:new V,skyColor:new W,groundColor:new W};break;case`RectAreaLight`:n={color:new W,position:new V,halfWidth:new V,halfHeight:new V};break}return e[t.id]=n,n}}}function ml(){let e={};return{get:function(t){if(e[t.id]!==void 0)return e[t.id];let n;switch(t.type){case`DirectionalLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new B};break;case`SpotLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new B};break;case`PointLight`:n={shadowIntensity:1,shadowBias:0,shadowNormalBias:0,shadowRadius:1,shadowMapSize:new B,shadowCameraNear:1,shadowCameraFar:1e3};break}return e[t.id]=n,n}}}var hl=0;function gl(e,t){return(t.castShadow?2:0)-(e.castShadow?2:0)+ +!!t.map-!!e.map}function _l(e){let t=new pl,n=ml(),r={version:0,hash:{directionalLength:-1,pointLength:-1,spotLength:-1,rectAreaLength:-1,hemiLength:-1,numDirectionalShadows:-1,numPointShadows:-1,numSpotShadows:-1,numSpotMaps:-1,numLightProbes:-1},ambient:[0,0,0],probe:[],directional:[],directionalShadow:[],directionalShadowMap:[],directionalShadowMatrix:[],spot:[],spotLightMap:[],spotShadow:[],spotShadowMap:[],spotLightMatrix:[],rectArea:[],rectAreaLTC1:null,rectAreaLTC2:null,point:[],pointShadow:[],pointShadowMap:[],pointShadowMatrix:[],hemi:[],numSpotLightShadowsWithMaps:0,numLightProbes:0};for(let e=0;e<9;e++)r.probe.push(new V);let i=new V,a=new U,o=new U;function s(i){let a=0,o=0,s=0;for(let e=0;e<9;e++)r.probe[e].set(0,0,0);let c=0,l=0,u=0,d=0,f=0,p=0,m=0,h=0,g=0,_=0,v=0;i.sort(gl);for(let e=0,y=i.length;e<y;e++){let y=i[e],b=y.color,x=y.intensity,S=y.distance,C=null;if(y.shadow&&y.shadow.map&&(C=y.shadow.map.texture.format===1030?y.shadow.map.texture:y.shadow.map.depthTexture||y.shadow.map.texture),y.isAmbientLight)a+=b.r*x,o+=b.g*x,s+=b.b*x;else if(y.isLightProbe){for(let e=0;e<9;e++)r.probe[e].addScaledVector(y.sh.coefficients[e],x);v++}else if(y.isDirectionalLight){let e=t.get(y);if(e.color.copy(y.color).multiplyScalar(y.intensity),y.castShadow){let e=y.shadow,t=n.get(y);t.shadowIntensity=e.intensity,t.shadowBias=e.bias,t.shadowNormalBias=e.normalBias,t.shadowRadius=e.radius,t.shadowMapSize=e.mapSize,r.directionalShadow[c]=t,r.directionalShadowMap[c]=C,r.directionalShadowMatrix[c]=y.shadow.matrix,p++}r.directional[c]=e,c++}else if(y.isSpotLight){let e=t.get(y);e.position.setFromMatrixPosition(y.matrixWorld),e.color.copy(b).multiplyScalar(x),e.distance=S,e.coneCos=Math.cos(y.angle),e.penumbraCos=Math.cos(y.angle*(1-y.penumbra)),e.decay=y.decay,r.spot[u]=e;let i=y.shadow;if(y.map&&(r.spotLightMap[g]=y.map,g++,i.updateMatrices(y),y.castShadow&&_++),r.spotLightMatrix[u]=i.matrix,y.castShadow){let e=n.get(y);e.shadowIntensity=i.intensity,e.shadowBias=i.bias,e.shadowNormalBias=i.normalBias,e.shadowRadius=i.radius,e.shadowMapSize=i.mapSize,r.spotShadow[u]=e,r.spotShadowMap[u]=C,h++}u++}else if(y.isRectAreaLight){let e=t.get(y);e.color.copy(b).multiplyScalar(x),e.halfWidth.set(y.width*.5,0,0),e.halfHeight.set(0,y.height*.5,0),r.rectArea[d]=e,d++}else if(y.isPointLight){let e=t.get(y);if(e.color.copy(y.color).multiplyScalar(y.intensity),e.distance=y.distance,e.decay=y.decay,y.castShadow){let e=y.shadow,t=n.get(y);t.shadowIntensity=e.intensity,t.shadowBias=e.bias,t.shadowNormalBias=e.normalBias,t.shadowRadius=e.radius,t.shadowMapSize=e.mapSize,t.shadowCameraNear=e.camera.near,t.shadowCameraFar=e.camera.far,r.pointShadow[l]=t,r.pointShadowMap[l]=C,r.pointShadowMatrix[l]=y.shadow.matrix,m++}r.point[l]=e,l++}else if(y.isHemisphereLight){let e=t.get(y);e.skyColor.copy(y.color).multiplyScalar(x),e.groundColor.copy(y.groundColor).multiplyScalar(x),r.hemi[f]=e,f++}}d>0&&(e.has(`OES_texture_float_linear`)===!0?(r.rectAreaLTC1=K.LTC_FLOAT_1,r.rectAreaLTC2=K.LTC_FLOAT_2):(r.rectAreaLTC1=K.LTC_HALF_1,r.rectAreaLTC2=K.LTC_HALF_2)),r.ambient[0]=a,r.ambient[1]=o,r.ambient[2]=s;let y=r.hash;(y.directionalLength!==c||y.pointLength!==l||y.spotLength!==u||y.rectAreaLength!==d||y.hemiLength!==f||y.numDirectionalShadows!==p||y.numPointShadows!==m||y.numSpotShadows!==h||y.numSpotMaps!==g||y.numLightProbes!==v)&&(r.directional.length=c,r.spot.length=u,r.rectArea.length=d,r.point.length=l,r.hemi.length=f,r.directionalShadow.length=p,r.directionalShadowMap.length=p,r.pointShadow.length=m,r.pointShadowMap.length=m,r.spotShadow.length=h,r.spotShadowMap.length=h,r.directionalShadowMatrix.length=p,r.pointShadowMatrix.length=m,r.spotLightMatrix.length=h+g-_,r.spotLightMap.length=g,r.numSpotLightShadowsWithMaps=_,r.numLightProbes=v,y.directionalLength=c,y.pointLength=l,y.spotLength=u,y.rectAreaLength=d,y.hemiLength=f,y.numDirectionalShadows=p,y.numPointShadows=m,y.numSpotShadows=h,y.numSpotMaps=g,y.numLightProbes=v,r.version=hl++)}function c(e,t){let n=0,s=0,c=0,l=0,u=0,d=t.matrixWorldInverse;for(let t=0,f=e.length;t<f;t++){let f=e[t];if(f.isDirectionalLight){let e=r.directional[n];e.direction.setFromMatrixPosition(f.matrixWorld),i.setFromMatrixPosition(f.target.matrixWorld),e.direction.sub(i),e.direction.transformDirection(d),n++}else if(f.isSpotLight){let e=r.spot[c];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),e.direction.setFromMatrixPosition(f.matrixWorld),i.setFromMatrixPosition(f.target.matrixWorld),e.direction.sub(i),e.direction.transformDirection(d),c++}else if(f.isRectAreaLight){let e=r.rectArea[l];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),o.identity(),a.copy(f.matrixWorld),a.premultiply(d),o.extractRotation(a),e.halfWidth.set(f.width*.5,0,0),e.halfHeight.set(0,f.height*.5,0),e.halfWidth.applyMatrix4(o),e.halfHeight.applyMatrix4(o),l++}else if(f.isPointLight){let e=r.point[s];e.position.setFromMatrixPosition(f.matrixWorld),e.position.applyMatrix4(d),s++}else if(f.isHemisphereLight){let e=r.hemi[u];e.direction.setFromMatrixPosition(f.matrixWorld),e.direction.transformDirection(d),u++}}}return{setup:s,setupView:c,state:r}}function vl(e){let t=new _l(e),n=[],r=[],i=[];function a(e){d.camera=e,n.length=0,r.length=0,i.length=0}function o(e){n.push(e)}function s(e){r.push(e)}function c(e){i.push(e)}function l(){t.setup(n)}function u(e){t.setupView(n,e)}let d={lightsArray:n,shadowsArray:r,lightProbeGridArray:i,camera:null,lights:t,transmissionRenderTarget:{},textureUnits:0};return{init:a,state:d,setupLights:l,setupLightsView:u,pushLight:o,pushShadow:s,pushLightProbeGrid:c}}function yl(e){let t=new WeakMap;function n(n,r=0){let i=t.get(n),a;return i===void 0?(a=new vl(e),t.set(n,[a])):r>=i.length?(a=new vl(e),i.push(a)):a=i[r],a}function r(){t=new WeakMap}return{get:n,dispose:r}}var bl=`void main() {
	gl_Position = vec4( position, 1.0 );
}`,xl=`uniform sampler2D shadow_pass;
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
}`,Sl=[new V(1,0,0),new V(-1,0,0),new V(0,1,0),new V(0,-1,0),new V(0,0,1),new V(0,0,-1)],Cl=[new V(0,-1,0),new V(0,-1,0),new V(0,0,1),new V(0,0,-1),new V(0,-1,0),new V(0,-1,0)],wl=new U,Tl=new V,El=new V;function Dl(e,t,n){let r=new ri,i=new B,a=new B,o=new Ft,s=new Ca,l=new wa,u={},f=n.maxTextureSize,p={0:1,1:0,2:2},m=new ya({defines:{VSM_SAMPLES:8},uniforms:{shadow_pass:{value:null},resolution:{value:new B},radius:{value:4}},vertexShader:bl,fragmentShader:xl}),h=m.clone();h.defines.HORIZONTAL_PASS=1;let g=new Cr;g.setAttribute(`position`,new cr(new Float32Array([-1,-1,.5,3,-1,.5,-1,3,.5]),3));let _=new Kr(g,m),v=this;this.enabled=!1,this.autoUpdate=!0,this.needsUpdate=!1,this.type=1;let S=this.type;this.render=function(t,n,s){if(v.enabled===!1||v.autoUpdate===!1&&v.needsUpdate===!1||t.length===0)return;this.type===2&&(L(`WebGLShadowMap: PCFSoftShadowMap has been deprecated. Using PCFShadowMap instead.`),this.type=1);let l=e.getRenderTarget(),u=e.getActiveCubeFace(),p=e.getActiveMipmapLevel(),m=e.state;m.setBlending(0),m.buffers.depth.getReversed()===!0?m.buffers.color.setClear(0,0,0,0):m.buffers.color.setClear(1,1,1,1),m.buffers.depth.setTest(!0),m.setScissorTest(!1);let h=S!==this.type;h&&n.traverse(function(e){e.material&&(Array.isArray(e.material)?e.material.forEach(e=>e.needsUpdate=!0):e.material.needsUpdate=!0)});for(let l=0,u=t.length;l<u;l++){let u=t[l],p=u.shadow;if(p===void 0){L(`WebGLShadowMap:`,u,`has no shadow.`);continue}if(p.autoUpdate===!1&&p.needsUpdate===!1)continue;i.copy(p.mapSize);let g=p.getFrameExtents();i.multiply(g),a.copy(p.mapSize),(i.x>f||i.y>f)&&(i.x>f&&(a.x=Math.floor(f/g.x),i.x=a.x*g.x,p.mapSize.x=a.x),i.y>f&&(a.y=Math.floor(f/g.y),i.y=a.y*g.y,p.mapSize.y=a.y));let _=e.state.buffers.depth.getReversed();if(p.camera._reversedDepth=_,p.map===null||h===!0){if(p.map!==null&&(p.map.depthTexture!==null&&(p.map.depthTexture.dispose(),p.map.depthTexture=null),p.map.dispose()),this.type===3){if(u.isPointLight){L(`WebGLShadowMap: VSM shadow maps are not supported for PointLights. Use PCF or BasicShadowMap instead.`);continue}p.map=new Lt(i.x,i.y,{format:M,type:x,minFilter:d,magFilter:d,generateMipmaps:!1}),p.map.texture.name=u.name+`.shadowMap`,p.map.depthTexture=new vi(i.x,i.y,b),p.map.depthTexture.name=u.name+`.shadowMapDepth`,p.map.depthTexture.format=A,p.map.depthTexture.compareFunction=null,p.map.depthTexture.minFilter=c,p.map.depthTexture.magFilter=c}else u.isPointLight?(p.map=new is(i.x),p.map.depthTexture=new yi(i.x,y)):(p.map=new Lt(i.x,i.y),p.map.depthTexture=new vi(i.x,i.y,y)),p.map.depthTexture.name=u.name+`.shadowMap`,p.map.depthTexture.format=A,this.type===1?(p.map.depthTexture.compareFunction=_?518:515,p.map.depthTexture.minFilter=d,p.map.depthTexture.magFilter=d):(p.map.depthTexture.compareFunction=null,p.map.depthTexture.minFilter=c,p.map.depthTexture.magFilter=c);p.camera.updateProjectionMatrix()}let v=p.map.isWebGLCubeRenderTarget?6:1;for(let t=0;t<v;t++){if(p.map.isWebGLCubeRenderTarget)e.setRenderTarget(p.map,t),e.clear();else{t===0&&(e.setRenderTarget(p.map),e.clear());let n=p.getViewport(t);o.set(a.x*n.x,a.y*n.y,a.x*n.z,a.y*n.w),m.viewport(o)}if(u.isPointLight){let e=p.camera,n=p.matrix,r=u.distance||e.far;r!==e.far&&(e.far=r,e.updateProjectionMatrix()),Tl.setFromMatrixPosition(u.matrixWorld),e.position.copy(Tl),El.copy(e.position),El.add(Sl[t]),e.up.copy(Cl[t]),e.lookAt(El),e.updateMatrixWorld(),n.makeTranslation(-Tl.x,-Tl.y,-Tl.z),wl.multiplyMatrices(e.projectionMatrix,e.matrixWorldInverse),p._frustum.setFromProjectionMatrix(wl,e.coordinateSystem,e.reversedDepth)}else p.updateMatrices(u);r=p.getFrustum(),T(n,s,p.camera,u,this.type)}p.isPointLightShadow!==!0&&this.type===3&&C(p,s),p.needsUpdate=!1}S=this.type,v.needsUpdate=!1,e.setRenderTarget(l,u,p)};function C(n,r){let a=t.update(_);m.defines.VSM_SAMPLES!==n.blurSamples&&(m.defines.VSM_SAMPLES=n.blurSamples,h.defines.VSM_SAMPLES=n.blurSamples,m.needsUpdate=!0,h.needsUpdate=!0),n.mapPass===null&&(n.mapPass=new Lt(i.x,i.y,{format:M,type:x})),m.uniforms.shadow_pass.value=n.map.depthTexture,m.uniforms.resolution.value=n.mapSize,m.uniforms.radius.value=n.radius,e.setRenderTarget(n.mapPass),e.clear(),e.renderBufferDirect(r,null,a,m,_,null),h.uniforms.shadow_pass.value=n.mapPass.texture,h.uniforms.resolution.value=n.mapSize,h.uniforms.radius.value=n.radius,e.setRenderTarget(n.map),e.clear(),e.renderBufferDirect(r,null,a,h,_,null)}function w(t,n,r,i){let a=null,o=r.isPointLight===!0?t.customDistanceMaterial:t.customDepthMaterial;if(o!==void 0)a=o;else if(a=r.isPointLight===!0?l:s,e.localClippingEnabled&&n.clipShadows===!0&&Array.isArray(n.clippingPlanes)&&n.clippingPlanes.length!==0||n.displacementMap&&n.displacementScale!==0||n.alphaMap&&n.alphaTest>0||n.map&&n.alphaTest>0||n.alphaToCoverage===!0){let e=a.uuid,t=n.uuid,r=u[e];r===void 0&&(r={},u[e]=r);let i=r[t];i===void 0&&(i=a.clone(),r[t]=i,n.addEventListener(`dispose`,E)),a=i}if(a.visible=n.visible,a.wireframe=n.wireframe,i===3?a.side=n.shadowSide===null?n.side:n.shadowSide:a.side=n.shadowSide===null?p[n.side]:n.shadowSide,a.alphaMap=n.alphaMap,a.alphaTest=n.alphaToCoverage===!0?.5:n.alphaTest,a.map=n.map,a.clipShadows=n.clipShadows,a.clippingPlanes=n.clippingPlanes,a.clipIntersection=n.clipIntersection,a.displacementMap=n.displacementMap,a.displacementScale=n.displacementScale,a.displacementBias=n.displacementBias,a.wireframeLinewidth=n.wireframeLinewidth,a.linewidth=n.linewidth,r.isPointLight===!0&&a.isMeshDistanceMaterial===!0){let t=e.properties.get(a);t.light=r}return a}function T(n,i,a,o,s){if(n.visible===!1)return;if(n.layers.test(i.layers)&&(n.isMesh||n.isLine||n.isPoints)&&(n.castShadow||n.receiveShadow&&s===3)&&(!n.frustumCulled||r.intersectsObject(n))){n.modelViewMatrix.multiplyMatrices(a.matrixWorldInverse,n.matrixWorld);let r=t.update(n),c=n.material;if(Array.isArray(c)){let t=r.groups;for(let l=0,u=t.length;l<u;l++){let u=t[l],d=c[u.materialIndex];if(d&&d.visible){let t=w(n,d,o,s);n.onBeforeShadow(e,n,i,a,r,t,u),e.renderBufferDirect(a,null,r,t,n,u),n.onAfterShadow(e,n,i,a,r,t,u)}}}else if(c.visible){let t=w(n,c,o,s);n.onBeforeShadow(e,n,i,a,r,t,null),e.renderBufferDirect(a,null,r,t,n,null),n.onAfterShadow(e,n,i,a,r,t,null)}}let c=n.children;for(let e=0,t=c.length;e<t;e++)T(c[e],i,a,o,s)}function E(e){e.target.removeEventListener(`dispose`,E);for(let t in u){let n=u[t],r=e.target.uuid;r in n&&(n[r].dispose(),delete n[r])}}}function Ol(e,t){function n(){let t=!1,n=new Ft,r=null,i=new Ft(0,0,0,0);return{setMask:function(n){r!==n&&!t&&(e.colorMask(n,n,n,n),r=n)},setLocked:function(e){t=e},setClear:function(t,r,a,o,s){s===!0&&(t*=o,r*=o,a*=o),n.set(t,r,a,o),i.equals(n)===!1&&(e.clearColor(t,r,a,o),i.copy(n))},reset:function(){t=!1,r=null,i.set(-1,0,0,0)}}}function r(){let n=!1,r=!1,i=null,a=null,o=null;return{setReversed:function(e){if(r!==e){let n=t.get(`EXT_clip_control`);e?n.clipControlEXT(n.LOWER_LEFT_EXT,n.ZERO_TO_ONE_EXT):n.clipControlEXT(n.LOWER_LEFT_EXT,n.NEGATIVE_ONE_TO_ONE_EXT),r=e;let i=o;o=null,this.setClear(i)}},getReversed:function(){return r},setTest:function(t){t?N(e.DEPTH_TEST):de(e.DEPTH_TEST)},setMask:function(t){i!==t&&!n&&(e.depthMask(t),i=t)},setFunc:function(t){if(r&&(t=st[t]),a!==t){switch(t){case 0:e.depthFunc(e.NEVER);break;case 1:e.depthFunc(e.ALWAYS);break;case 2:e.depthFunc(e.LESS);break;case 3:e.depthFunc(e.LEQUAL);break;case 4:e.depthFunc(e.EQUAL);break;case 5:e.depthFunc(e.GEQUAL);break;case 6:e.depthFunc(e.GREATER);break;case 7:e.depthFunc(e.NOTEQUAL);break;default:e.depthFunc(e.LEQUAL)}a=t}},setLocked:function(e){n=e},setClear:function(t){o!==t&&(o=t,r&&(t=1-t),e.clearDepth(t))},reset:function(){n=!1,i=null,a=null,o=null,r=!1}}}function i(){let t=!1,n=null,r=null,i=null,a=null,o=null,s=null,c=null,l=null;return{setTest:function(n){t||(n?N(e.STENCIL_TEST):de(e.STENCIL_TEST))},setMask:function(r){n!==r&&!t&&(e.stencilMask(r),n=r)},setFunc:function(t,n,o){(r!==t||i!==n||a!==o)&&(e.stencilFunc(t,n,o),r=t,i=n,a=o)},setOp:function(t,n,r){(o!==t||s!==n||c!==r)&&(e.stencilOp(t,n,r),o=t,s=n,c=r)},setLocked:function(e){t=e},setClear:function(t){l!==t&&(e.clearStencil(t),l=t)},reset:function(){t=!1,n=null,r=null,i=null,a=null,o=null,s=null,c=null,l=null}}}let a=new n,o=new r,s=new i,c=new WeakMap,l=new WeakMap,u={},d={},f={},p=new WeakMap,m=[],h=null,g=!1,_=null,v=null,y=null,b=null,x=null,S=null,C=null,w=new W(0,0,0),T=0,E=!1,D=null,O=null,k=null,A=null,ee=null,te=e.getParameter(e.MAX_COMBINED_TEXTURE_IMAGE_UNITS),j=!1,M=0,ne=e.getParameter(e.VERSION);ne.indexOf(`WebGL`)===-1?ne.indexOf(`OpenGL ES`)!==-1&&(M=parseFloat(/^OpenGL ES (\d)/.exec(ne)[1]),j=M>=2):(M=parseFloat(/^WebGL (\d)/.exec(ne)[1]),j=M>=1);let re=null,ie={},ae=e.getParameter(e.SCISSOR_BOX),oe=e.getParameter(e.VIEWPORT),se=new Ft().fromArray(ae),ce=new Ft().fromArray(oe);function le(t,n,r,i){let a=new Uint8Array(4),o=e.createTexture();e.bindTexture(t,o),e.texParameteri(t,e.TEXTURE_MIN_FILTER,e.NEAREST),e.texParameteri(t,e.TEXTURE_MAG_FILTER,e.NEAREST);for(let o=0;o<r;o++)t===e.TEXTURE_3D||t===e.TEXTURE_2D_ARRAY?e.texImage3D(n,0,e.RGBA,1,1,i,0,e.RGBA,e.UNSIGNED_BYTE,a):e.texImage2D(n+o,0,e.RGBA,1,1,0,e.RGBA,e.UNSIGNED_BYTE,a);return o}let ue={};ue[e.TEXTURE_2D]=le(e.TEXTURE_2D,e.TEXTURE_2D,1),ue[e.TEXTURE_CUBE_MAP]=le(e.TEXTURE_CUBE_MAP,e.TEXTURE_CUBE_MAP_POSITIVE_X,6),ue[e.TEXTURE_2D_ARRAY]=le(e.TEXTURE_2D_ARRAY,e.TEXTURE_2D_ARRAY,1,1),ue[e.TEXTURE_3D]=le(e.TEXTURE_3D,e.TEXTURE_3D,1,1),a.setClear(0,0,0,1),o.setClear(1),s.setClear(0),N(e.DEPTH_TEST),o.setFunc(3),ye(!1),be(1),N(e.CULL_FACE),_e(0);function N(t){u[t]!==!0&&(e.enable(t),u[t]=!0)}function de(t){u[t]!==!1&&(e.disable(t),u[t]=!1)}function fe(t,n){return f[t]===n?!1:(e.bindFramebuffer(t,n),f[t]=n,t===e.DRAW_FRAMEBUFFER&&(f[e.FRAMEBUFFER]=n),t===e.FRAMEBUFFER&&(f[e.DRAW_FRAMEBUFFER]=n),!0)}function pe(t,n){let r=m,i=!1;if(t){r=p.get(n),r===void 0&&(r=[],p.set(n,r));let a=t.textures;if(r.length!==a.length||r[0]!==e.COLOR_ATTACHMENT0){for(let t=0,n=a.length;t<n;t++)r[t]=e.COLOR_ATTACHMENT0+t;r.length=a.length,i=!0}}else r[0]!==e.BACK&&(r[0]=e.BACK,i=!0);i&&e.drawBuffers(r)}function me(t){return h===t?!1:(e.useProgram(t),h=t,!0)}let he={100:e.FUNC_ADD,101:e.FUNC_SUBTRACT,102:e.FUNC_REVERSE_SUBTRACT};he[103]=e.MIN,he[104]=e.MAX;let ge={200:e.ZERO,201:e.ONE,202:e.SRC_COLOR,204:e.SRC_ALPHA,210:e.SRC_ALPHA_SATURATE,208:e.DST_COLOR,206:e.DST_ALPHA,203:e.ONE_MINUS_SRC_COLOR,205:e.ONE_MINUS_SRC_ALPHA,209:e.ONE_MINUS_DST_COLOR,207:e.ONE_MINUS_DST_ALPHA,211:e.CONSTANT_COLOR,212:e.ONE_MINUS_CONSTANT_COLOR,213:e.CONSTANT_ALPHA,214:e.ONE_MINUS_CONSTANT_ALPHA};function _e(t,n,r,i,a,o,s,c,l,u){if(t===0){g===!0&&(de(e.BLEND),g=!1);return}if(g===!1&&(N(e.BLEND),g=!0),t!==5){if(t!==_||u!==E){if((v!==100||x!==100)&&(e.blendEquation(e.FUNC_ADD),v=100,x=100),u)switch(t){case 1:e.blendFuncSeparate(e.ONE,e.ONE_MINUS_SRC_ALPHA,e.ONE,e.ONE_MINUS_SRC_ALPHA);break;case 2:e.blendFunc(e.ONE,e.ONE);break;case 3:e.blendFuncSeparate(e.ZERO,e.ONE_MINUS_SRC_COLOR,e.ZERO,e.ONE);break;case 4:e.blendFuncSeparate(e.DST_COLOR,e.ONE_MINUS_SRC_ALPHA,e.ZERO,e.ONE);break;default:R(`WebGLState: Invalid blending: `,t);break}else switch(t){case 1:e.blendFuncSeparate(e.SRC_ALPHA,e.ONE_MINUS_SRC_ALPHA,e.ONE,e.ONE_MINUS_SRC_ALPHA);break;case 2:e.blendFuncSeparate(e.SRC_ALPHA,e.ONE,e.ONE,e.ONE);break;case 3:R(`WebGLState: SubtractiveBlending requires material.premultipliedAlpha = true`);break;case 4:R(`WebGLState: MultiplyBlending requires material.premultipliedAlpha = true`);break;default:R(`WebGLState: Invalid blending: `,t);break}y=null,b=null,S=null,C=null,w.set(0,0,0),T=0,_=t,E=u}return}a||=n,o||=r,s||=i,(n!==v||a!==x)&&(e.blendEquationSeparate(he[n],he[a]),v=n,x=a),(r!==y||i!==b||o!==S||s!==C)&&(e.blendFuncSeparate(ge[r],ge[i],ge[o],ge[s]),y=r,b=i,S=o,C=s),(c.equals(w)===!1||l!==T)&&(e.blendColor(c.r,c.g,c.b,l),w.copy(c),T=l),_=t,E=!1}function ve(t,n){t.side===2?de(e.CULL_FACE):N(e.CULL_FACE);let r=t.side===1;n&&(r=!r),ye(r),t.blending===1&&t.transparent===!1?_e(0):_e(t.blending,t.blendEquation,t.blendSrc,t.blendDst,t.blendEquationAlpha,t.blendSrcAlpha,t.blendDstAlpha,t.blendColor,t.blendAlpha,t.premultipliedAlpha),o.setFunc(t.depthFunc),o.setTest(t.depthTest),o.setMask(t.depthWrite),a.setMask(t.colorWrite);let i=t.stencilWrite;s.setTest(i),i&&(s.setMask(t.stencilWriteMask),s.setFunc(t.stencilFunc,t.stencilRef,t.stencilFuncMask),s.setOp(t.stencilFail,t.stencilZFail,t.stencilZPass)),Se(t.polygonOffset,t.polygonOffsetFactor,t.polygonOffsetUnits),t.alphaToCoverage===!0?N(e.SAMPLE_ALPHA_TO_COVERAGE):de(e.SAMPLE_ALPHA_TO_COVERAGE)}function ye(t){D!==t&&(t?e.frontFace(e.CW):e.frontFace(e.CCW),D=t)}function be(t){t===0?de(e.CULL_FACE):(N(e.CULL_FACE),t!==O&&(t===1?e.cullFace(e.BACK):t===2?e.cullFace(e.FRONT):e.cullFace(e.FRONT_AND_BACK))),O=t}function xe(t){t!==k&&(j&&e.lineWidth(t),k=t)}function Se(t,n,r){t?(N(e.POLYGON_OFFSET_FILL),(A!==n||ee!==r)&&(A=n,ee=r,o.getReversed()&&(n=-n),e.polygonOffset(n,r))):de(e.POLYGON_OFFSET_FILL)}function Ce(t){t?N(e.SCISSOR_TEST):de(e.SCISSOR_TEST)}function we(t){t===void 0&&(t=e.TEXTURE0+te-1),re!==t&&(e.activeTexture(t),re=t)}function Te(t,n,r){r===void 0&&(r=re===null?e.TEXTURE0+te-1:re);let i=ie[r];i===void 0&&(i={type:void 0,texture:void 0},ie[r]=i),(i.type!==t||i.texture!==n)&&(re!==r&&(e.activeTexture(r),re=r),e.bindTexture(t,n||ue[t]),i.type=t,i.texture=n)}function Ee(){let t=ie[re];t!==void 0&&t.type!==void 0&&(e.bindTexture(t.type,null),t.type=void 0,t.texture=void 0)}function De(){try{e.compressedTexImage2D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Oe(){try{e.compressedTexImage3D(...arguments)}catch(e){R(`WebGLState:`,e)}}function ke(){try{e.texSubImage2D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Ae(){try{e.texSubImage3D(...arguments)}catch(e){R(`WebGLState:`,e)}}function je(){try{e.compressedTexSubImage2D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Me(){try{e.compressedTexSubImage3D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Ne(){try{e.texStorage2D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Pe(){try{e.texStorage3D(...arguments)}catch(e){R(`WebGLState:`,e)}}function P(){try{e.texImage2D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Fe(){try{e.texImage3D(...arguments)}catch(e){R(`WebGLState:`,e)}}function Ie(t){return d[t]===void 0?e.getParameter(t):d[t]}function Le(t,n){d[t]!==n&&(e.pixelStorei(t,n),d[t]=n)}function F(t){se.equals(t)===!1&&(e.scissor(t.x,t.y,t.z,t.w),se.copy(t))}function Re(t){ce.equals(t)===!1&&(e.viewport(t.x,t.y,t.z,t.w),ce.copy(t))}function I(t,n){let r=l.get(n);r===void 0&&(r=new WeakMap,l.set(n,r));let i=r.get(t);i===void 0&&(i=e.getUniformBlockIndex(n,t.name),r.set(t,i))}function ze(t,n){let r=l.get(n).get(t);c.get(n)!==r&&(e.uniformBlockBinding(n,r,t.__bindingPointIndex),c.set(n,r))}function Be(){e.disable(e.BLEND),e.disable(e.CULL_FACE),e.disable(e.DEPTH_TEST),e.disable(e.POLYGON_OFFSET_FILL),e.disable(e.SCISSOR_TEST),e.disable(e.STENCIL_TEST),e.disable(e.SAMPLE_ALPHA_TO_COVERAGE),e.blendEquation(e.FUNC_ADD),e.blendFunc(e.ONE,e.ZERO),e.blendFuncSeparate(e.ONE,e.ZERO,e.ONE,e.ZERO),e.blendColor(0,0,0,0),e.colorMask(!0,!0,!0,!0),e.clearColor(0,0,0,0),e.depthMask(!0),e.depthFunc(e.LESS),o.setReversed(!1),e.clearDepth(1),e.stencilMask(4294967295),e.stencilFunc(e.ALWAYS,0,4294967295),e.stencilOp(e.KEEP,e.KEEP,e.KEEP),e.clearStencil(0),e.cullFace(e.BACK),e.frontFace(e.CCW),e.polygonOffset(0,0),e.activeTexture(e.TEXTURE0),e.bindFramebuffer(e.FRAMEBUFFER,null),e.bindFramebuffer(e.DRAW_FRAMEBUFFER,null),e.bindFramebuffer(e.READ_FRAMEBUFFER,null),e.useProgram(null),e.lineWidth(1),e.scissor(0,0,e.canvas.width,e.canvas.height),e.viewport(0,0,e.canvas.width,e.canvas.height),e.pixelStorei(e.PACK_ALIGNMENT,4),e.pixelStorei(e.UNPACK_ALIGNMENT,4),e.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,!1),e.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,!1),e.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,e.BROWSER_DEFAULT_WEBGL),e.pixelStorei(e.PACK_ROW_LENGTH,0),e.pixelStorei(e.PACK_SKIP_PIXELS,0),e.pixelStorei(e.PACK_SKIP_ROWS,0),e.pixelStorei(e.UNPACK_ROW_LENGTH,0),e.pixelStorei(e.UNPACK_IMAGE_HEIGHT,0),e.pixelStorei(e.UNPACK_SKIP_PIXELS,0),e.pixelStorei(e.UNPACK_SKIP_ROWS,0),e.pixelStorei(e.UNPACK_SKIP_IMAGES,0),u={},d={},re=null,ie={},f={},p=new WeakMap,m=[],h=null,g=!1,_=null,v=null,y=null,b=null,x=null,S=null,C=null,w=new W(0,0,0),T=0,E=!1,D=null,O=null,k=null,A=null,ee=null,se.set(0,0,e.canvas.width,e.canvas.height),ce.set(0,0,e.canvas.width,e.canvas.height),a.reset(),o.reset(),s.reset()}return{buffers:{color:a,depth:o,stencil:s},enable:N,disable:de,bindFramebuffer:fe,drawBuffers:pe,useProgram:me,setBlending:_e,setMaterial:ve,setFlipSided:ye,setCullFace:be,setLineWidth:xe,setPolygonOffset:Se,setScissorTest:Ce,activeTexture:we,bindTexture:Te,unbindTexture:Ee,compressedTexImage2D:De,compressedTexImage3D:Oe,texImage2D:P,texImage3D:Fe,pixelStorei:Le,getParameter:Ie,updateUBOMapping:I,uniformBlockBinding:ze,texStorage2D:Ne,texStorage3D:Pe,texSubImage2D:ke,texSubImage3D:Ae,compressedTexSubImage2D:je,compressedTexSubImage3D:Me,scissor:F,viewport:Re,reset:Be}}function kl(e,t,n,r,i,m,h){let g=t.has(`WEBGL_multisampled_render_to_texture`)?t.get(`WEBGL_multisampled_render_to_texture`):null,_=typeof navigator>`u`?!1:/OculusBrowser/g.test(navigator.userAgent),v=new B,y=new WeakMap,b=new Set,x,S=new WeakMap,C=!1;try{C=typeof OffscreenCanvas<`u`&&new OffscreenCanvas(1,1).getContext(`2d`)!==null}catch{}function w(e,t){return C?new OffscreenCanvas(e,t):$e(`canvas`)}function T(e,t,n){let r=1,i=Ie(e);if((i.width>n||i.height>n)&&(r=n/Math.max(i.width,i.height)),r<1)if(typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement||typeof HTMLCanvasElement<`u`&&e instanceof HTMLCanvasElement||typeof ImageBitmap<`u`&&e instanceof ImageBitmap||typeof VideoFrame<`u`&&e instanceof VideoFrame){let n=Math.floor(r*i.width),a=Math.floor(r*i.height);x===void 0&&(x=w(n,a));let o=t?w(n,a):x;return o.width=n,o.height=a,o.getContext(`2d`).drawImage(e,0,0,n,a),L(`WebGLRenderer: Texture has been resized from (`+i.width+`x`+i.height+`) to (`+n+`x`+a+`).`),o}else return`data`in e&&L(`WebGLRenderer: Image in DataTexture is too big (`+i.width+`x`+i.height+`).`),e;return e}function E(e){return e.generateMipmaps}function D(t){e.generateMipmap(t)}function O(t){return t.isWebGLCubeRenderTarget?e.TEXTURE_CUBE_MAP:t.isWebGL3DRenderTarget?e.TEXTURE_3D:t.isWebGLArrayRenderTarget||t.isCompressedArrayTexture?e.TEXTURE_2D_ARRAY:e.TEXTURE_2D}function k(n,r,i,a,o,s=!1){if(n!==null){if(e[n]!==void 0)return e[n];L(`WebGLRenderer: Attempt to use non-existing WebGL internal format '`+n+`'`)}let c;a&&(c=t.get(`EXT_texture_norm16`),c||L(`WebGLRenderer: Unable to use normalized textures without EXT_texture_norm16 extension`));let l=r;if(r===e.RED&&(i===e.FLOAT&&(l=e.R32F),i===e.HALF_FLOAT&&(l=e.R16F),i===e.UNSIGNED_BYTE&&(l=e.R8),i===e.UNSIGNED_SHORT&&c&&(l=c.R16_EXT),i===e.SHORT&&c&&(l=c.R16_SNORM_EXT)),r===e.RED_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.R8UI),i===e.UNSIGNED_SHORT&&(l=e.R16UI),i===e.UNSIGNED_INT&&(l=e.R32UI),i===e.BYTE&&(l=e.R8I),i===e.SHORT&&(l=e.R16I),i===e.INT&&(l=e.R32I)),r===e.RG&&(i===e.FLOAT&&(l=e.RG32F),i===e.HALF_FLOAT&&(l=e.RG16F),i===e.UNSIGNED_BYTE&&(l=e.RG8),i===e.UNSIGNED_SHORT&&c&&(l=c.RG16_EXT),i===e.SHORT&&c&&(l=c.RG16_SNORM_EXT)),r===e.RG_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RG8UI),i===e.UNSIGNED_SHORT&&(l=e.RG16UI),i===e.UNSIGNED_INT&&(l=e.RG32UI),i===e.BYTE&&(l=e.RG8I),i===e.SHORT&&(l=e.RG16I),i===e.INT&&(l=e.RG32I)),r===e.RGB_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RGB8UI),i===e.UNSIGNED_SHORT&&(l=e.RGB16UI),i===e.UNSIGNED_INT&&(l=e.RGB32UI),i===e.BYTE&&(l=e.RGB8I),i===e.SHORT&&(l=e.RGB16I),i===e.INT&&(l=e.RGB32I)),r===e.RGBA_INTEGER&&(i===e.UNSIGNED_BYTE&&(l=e.RGBA8UI),i===e.UNSIGNED_SHORT&&(l=e.RGBA16UI),i===e.UNSIGNED_INT&&(l=e.RGBA32UI),i===e.BYTE&&(l=e.RGBA8I),i===e.SHORT&&(l=e.RGBA16I),i===e.INT&&(l=e.RGBA32I)),r===e.RGB&&(i===e.UNSIGNED_SHORT&&c&&(l=c.RGB16_EXT),i===e.SHORT&&c&&(l=c.RGB16_SNORM_EXT),i===e.UNSIGNED_INT_5_9_9_9_REV&&(l=e.RGB9_E5),i===e.UNSIGNED_INT_10F_11F_11F_REV&&(l=e.R11F_G11F_B10F)),r===e.RGBA){let t=s?Ke:wt.getTransfer(o);i===e.FLOAT&&(l=e.RGBA32F),i===e.HALF_FLOAT&&(l=e.RGBA16F),i===e.UNSIGNED_BYTE&&(l=t===`srgb`?e.SRGB8_ALPHA8:e.RGBA8),i===e.UNSIGNED_SHORT&&c&&(l=c.RGBA16_EXT),i===e.SHORT&&c&&(l=c.RGBA16_SNORM_EXT),i===e.UNSIGNED_SHORT_4_4_4_4&&(l=e.RGBA4),i===e.UNSIGNED_SHORT_5_5_5_1&&(l=e.RGB5_A1)}return(l===e.R16F||l===e.R32F||l===e.RG16F||l===e.RG32F||l===e.RGBA16F||l===e.RGBA32F)&&t.get(`EXT_color_buffer_float`),l}function A(t,n){let r;return t?n===null||n===1014||n===1020?r=e.DEPTH24_STENCIL8:n===1015?r=e.DEPTH32F_STENCIL8:n===1012&&(r=e.DEPTH24_STENCIL8,L(`DepthTexture: 16 bit depth attachment is not supported with stencil. Using 24-bit attachment.`)):n===null||n===1014||n===1020?r=e.DEPTH_COMPONENT24:n===1015?r=e.DEPTH_COMPONENT32F:n===1012&&(r=e.DEPTH_COMPONENT16),r}function te(e,t){return E(e)===!0||e.isFramebufferTexture&&e.minFilter!==1003&&e.minFilter!==1006?Math.log2(Math.max(t.width,t.height))+1:e.mipmaps!==void 0&&e.mipmaps.length>0?e.mipmaps.length:e.isCompressedTexture&&Array.isArray(e.image)?t.mipmaps.length:1}function j(e){let t=e.target;t.removeEventListener(`dispose`,j),ne(t),t.isVideoTexture&&y.delete(t),t.isHTMLTexture&&b.delete(t)}function M(e){let t=e.target;t.removeEventListener(`dispose`,M),ie(t)}function ne(e){let t=r.get(e);if(t.__webglInit===void 0)return;let n=e.source,i=S.get(n);if(i){let r=i[t.__cacheKey];r.usedTimes--,r.usedTimes===0&&re(e),Object.keys(i).length===0&&S.delete(n)}r.remove(e)}function re(t){let n=r.get(t);e.deleteTexture(n.__webglTexture);let i=t.source,a=S.get(i);delete a[n.__cacheKey],h.memory.textures--}function ie(t){let n=r.get(t);if(t.depthTexture&&(t.depthTexture.dispose(),r.remove(t.depthTexture)),t.isWebGLCubeRenderTarget)for(let t=0;t<6;t++){if(Array.isArray(n.__webglFramebuffer[t]))for(let r=0;r<n.__webglFramebuffer[t].length;r++)e.deleteFramebuffer(n.__webglFramebuffer[t][r]);else e.deleteFramebuffer(n.__webglFramebuffer[t]);n.__webglDepthbuffer&&e.deleteRenderbuffer(n.__webglDepthbuffer[t])}else{if(Array.isArray(n.__webglFramebuffer))for(let t=0;t<n.__webglFramebuffer.length;t++)e.deleteFramebuffer(n.__webglFramebuffer[t]);else e.deleteFramebuffer(n.__webglFramebuffer);if(n.__webglDepthbuffer&&e.deleteRenderbuffer(n.__webglDepthbuffer),n.__webglMultisampledFramebuffer&&e.deleteFramebuffer(n.__webglMultisampledFramebuffer),n.__webglColorRenderbuffer)for(let t=0;t<n.__webglColorRenderbuffer.length;t++)n.__webglColorRenderbuffer[t]&&e.deleteRenderbuffer(n.__webglColorRenderbuffer[t]);n.__webglDepthRenderbuffer&&e.deleteRenderbuffer(n.__webglDepthRenderbuffer)}let i=t.textures;for(let t=0,n=i.length;t<n;t++){let n=r.get(i[t]);n.__webglTexture&&(e.deleteTexture(n.__webglTexture),h.memory.textures--),r.remove(i[t])}r.remove(t)}let ae=0;function oe(){ae=0}function se(){return ae}function ce(e){ae=e}function le(){let e=ae;return e>=i.maxTextures&&L(`WebGLTextures: Trying to use `+e+` texture units while this GPU supports only `+i.maxTextures),ae+=1,e}function ue(e){let t=[];return t.push(e.wrapS),t.push(e.wrapT),t.push(e.wrapR||0),t.push(e.magFilter),t.push(e.minFilter),t.push(e.anisotropy),t.push(e.internalFormat),t.push(e.format),t.push(e.type),t.push(e.generateMipmaps),t.push(e.premultiplyAlpha),t.push(e.flipY),t.push(e.unpackAlignment),t.push(e.colorSpace),t.join()}function N(t,i){let a=r.get(t);if(t.isVideoTexture&&P(t),t.isRenderTargetTexture===!1&&t.isExternalTexture!==!0&&t.version>0&&a.__version!==t.version){let e=t.image;if(e===null)L(`WebGLRenderer: Texture marked for update but no image data found.`);else if(e.complete===!1)L(`WebGLRenderer: Texture marked for update but image is incomplete`);else{xe(a,t,i);return}}else t.isExternalTexture&&(a.__webglTexture=t.sourceTexture?t.sourceTexture:null);n.bindTexture(e.TEXTURE_2D,a.__webglTexture,e.TEXTURE0+i)}function de(t,i){let a=r.get(t);if(t.isRenderTargetTexture===!1&&t.version>0&&a.__version!==t.version){xe(a,t,i);return}else t.isExternalTexture&&(a.__webglTexture=t.sourceTexture?t.sourceTexture:null);n.bindTexture(e.TEXTURE_2D_ARRAY,a.__webglTexture,e.TEXTURE0+i)}function fe(t,i){let a=r.get(t);if(t.isRenderTargetTexture===!1&&t.version>0&&a.__version!==t.version){xe(a,t,i);return}n.bindTexture(e.TEXTURE_3D,a.__webglTexture,e.TEXTURE0+i)}function pe(t,i){let a=r.get(t);if(t.isCubeDepthTexture!==!0&&t.version>0&&a.__version!==t.version){Se(a,t,i);return}n.bindTexture(e.TEXTURE_CUBE_MAP,a.__webglTexture,e.TEXTURE0+i)}let me={[a]:e.REPEAT,[o]:e.CLAMP_TO_EDGE,[s]:e.MIRRORED_REPEAT},he={[c]:e.NEAREST,[l]:e.NEAREST_MIPMAP_NEAREST,[u]:e.NEAREST_MIPMAP_LINEAR,[d]:e.LINEAR,[f]:e.LINEAR_MIPMAP_NEAREST,[p]:e.LINEAR_MIPMAP_LINEAR},ge={512:e.NEVER,519:e.ALWAYS,513:e.LESS,515:e.LEQUAL,514:e.EQUAL,518:e.GEQUAL,516:e.GREATER,517:e.NOTEQUAL};function _e(n,a){if(a.type===1015&&t.has(`OES_texture_float_linear`)===!1&&(a.magFilter===1006||a.magFilter===1007||a.magFilter===1005||a.magFilter===1008||a.minFilter===1006||a.minFilter===1007||a.minFilter===1005||a.minFilter===1008)&&L(`WebGLRenderer: Unable to use linear filtering with floating point textures. OES_texture_float_linear not supported on this device.`),e.texParameteri(n,e.TEXTURE_WRAP_S,me[a.wrapS]),e.texParameteri(n,e.TEXTURE_WRAP_T,me[a.wrapT]),(n===e.TEXTURE_3D||n===e.TEXTURE_2D_ARRAY)&&e.texParameteri(n,e.TEXTURE_WRAP_R,me[a.wrapR]),e.texParameteri(n,e.TEXTURE_MAG_FILTER,he[a.magFilter]),e.texParameteri(n,e.TEXTURE_MIN_FILTER,he[a.minFilter]),a.compareFunction&&(e.texParameteri(n,e.TEXTURE_COMPARE_MODE,e.COMPARE_REF_TO_TEXTURE),e.texParameteri(n,e.TEXTURE_COMPARE_FUNC,ge[a.compareFunction])),t.has(`EXT_texture_filter_anisotropic`)===!0){if(a.magFilter===1003||a.minFilter!==1005&&a.minFilter!==1008||a.type===1015&&t.has(`OES_texture_float_linear`)===!1)return;if(a.anisotropy>1||r.get(a).__currentAnisotropy){let o=t.get(`EXT_texture_filter_anisotropic`);e.texParameterf(n,o.TEXTURE_MAX_ANISOTROPY_EXT,Math.min(a.anisotropy,i.getMaxAnisotropy())),r.get(a).__currentAnisotropy=a.anisotropy}}}function ve(t,n){let r=!1;t.__webglInit===void 0&&(t.__webglInit=!0,n.addEventListener(`dispose`,j));let i=n.source,a=S.get(i);a===void 0&&(a={},S.set(i,a));let o=ue(n);if(o!==t.__cacheKey){a[o]===void 0&&(a[o]={texture:e.createTexture(),usedTimes:0},h.memory.textures++,r=!0),a[o].usedTimes++;let i=a[t.__cacheKey];i!==void 0&&(a[t.__cacheKey].usedTimes--,i.usedTimes===0&&re(n)),t.__cacheKey=o,t.__webglTexture=a[o].texture}return r}function ye(e,t,n){return Math.floor(Math.floor(e/n)/t)}function be(t,r,i,a){let o=t.updateRanges;if(o.length===0)n.texSubImage2D(e.TEXTURE_2D,0,0,0,r.width,r.height,i,a,r.data);else{o.sort((e,t)=>e.start-t.start);let s=0;for(let e=1;e<o.length;e++){let t=o[s],n=o[e],i=t.start+t.count,a=ye(n.start,r.width,4),c=ye(t.start,r.width,4);n.start<=i+1&&a===c&&ye(n.start+n.count-1,r.width,4)===a?t.count=Math.max(t.count,n.start+n.count-t.start):(++s,o[s]=n)}o.length=s+1;let c=n.getParameter(e.UNPACK_ROW_LENGTH),l=n.getParameter(e.UNPACK_SKIP_PIXELS),u=n.getParameter(e.UNPACK_SKIP_ROWS);n.pixelStorei(e.UNPACK_ROW_LENGTH,r.width);for(let t=0,s=o.length;t<s;t++){let s=o[t],c=Math.floor(s.start/4),l=Math.ceil(s.count/4),u=c%r.width,d=Math.floor(c/r.width),f=l;n.pixelStorei(e.UNPACK_SKIP_PIXELS,u),n.pixelStorei(e.UNPACK_SKIP_ROWS,d),n.texSubImage2D(e.TEXTURE_2D,0,u,d,f,1,i,a,r.data)}t.clearUpdateRanges(),n.pixelStorei(e.UNPACK_ROW_LENGTH,c),n.pixelStorei(e.UNPACK_SKIP_PIXELS,l),n.pixelStorei(e.UNPACK_SKIP_ROWS,u)}}function xe(t,a,o){let s=e.TEXTURE_2D;(a.isDataArrayTexture||a.isCompressedArrayTexture)&&(s=e.TEXTURE_2D_ARRAY),a.isData3DTexture&&(s=e.TEXTURE_3D);let c=ve(t,a),l=a.source;n.bindTexture(s,t.__webglTexture,e.TEXTURE0+o);let u=r.get(l);if(l.version!==u.__version||c===!0){if(n.activeTexture(e.TEXTURE0+o),!(typeof ImageBitmap<`u`&&a.image instanceof ImageBitmap)){let t=wt.getPrimaries(wt.workingColorSpace),r=a.colorSpace===``?null:wt.getPrimaries(a.colorSpace),i=a.colorSpace===``||t===r?e.NONE:e.BROWSER_DEFAULT_WEBGL;n.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,a.flipY),n.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,a.premultiplyAlpha),n.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,i)}n.pixelStorei(e.UNPACK_ALIGNMENT,a.unpackAlignment);let t=T(a.image,!1,i.maxTextureSize);t=Fe(a,t);let r=m.convert(a.format,a.colorSpace),d=m.convert(a.type),f=k(a.internalFormat,r,d,a.normalized,a.colorSpace,a.isVideoTexture);_e(s,a);let p,h=a.mipmaps,g=a.isVideoTexture!==!0,_=u.__version===void 0||c===!0,v=l.dataReady,y=te(a,t);if(a.isDepthTexture)f=A(a.format===ee,a.type),_&&(g?n.texStorage2D(e.TEXTURE_2D,1,f,t.width,t.height):n.texImage2D(e.TEXTURE_2D,0,f,t.width,t.height,0,r,d,null));else if(a.isDataTexture)if(h.length>0){g&&_&&n.texStorage2D(e.TEXTURE_2D,y,f,h[0].width,h[0].height);for(let t=0,i=h.length;t<i;t++)p=h[t],g?v&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,p.width,p.height,r,d,p.data):n.texImage2D(e.TEXTURE_2D,t,f,p.width,p.height,0,r,d,p.data);a.generateMipmaps=!1}else g?(_&&n.texStorage2D(e.TEXTURE_2D,y,f,t.width,t.height),v&&be(a,t,r,d)):n.texImage2D(e.TEXTURE_2D,0,f,t.width,t.height,0,r,d,t.data);else if(a.isCompressedTexture)if(a.isCompressedArrayTexture){g&&_&&n.texStorage3D(e.TEXTURE_2D_ARRAY,y,f,h[0].width,h[0].height,t.depth);for(let i=0,o=h.length;i<o;i++)if(p=h[i],a.format!==1023)if(r!==null)if(g){if(v)if(a.layerUpdates.size>0){let t=To(p.width,p.height,a.format,a.type);for(let o of a.layerUpdates){let a=p.data.subarray(o*t/p.data.BYTES_PER_ELEMENT,(o+1)*t/p.data.BYTES_PER_ELEMENT);n.compressedTexSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,o,p.width,p.height,1,r,a)}a.clearLayerUpdates()}else n.compressedTexSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,0,p.width,p.height,t.depth,r,p.data)}else n.compressedTexImage3D(e.TEXTURE_2D_ARRAY,i,f,p.width,p.height,t.depth,0,p.data,0,0);else L(`WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()`);else g?v&&n.texSubImage3D(e.TEXTURE_2D_ARRAY,i,0,0,0,p.width,p.height,t.depth,r,d,p.data):n.texImage3D(e.TEXTURE_2D_ARRAY,i,f,p.width,p.height,t.depth,0,r,d,p.data)}else{g&&_&&n.texStorage2D(e.TEXTURE_2D,y,f,h[0].width,h[0].height);for(let t=0,i=h.length;t<i;t++)p=h[t],a.format===1023?g?v&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,p.width,p.height,r,d,p.data):n.texImage2D(e.TEXTURE_2D,t,f,p.width,p.height,0,r,d,p.data):r===null?L(`WebGLRenderer: Attempt to load unsupported compressed texture format in .uploadTexture()`):g?v&&n.compressedTexSubImage2D(e.TEXTURE_2D,t,0,0,p.width,p.height,r,p.data):n.compressedTexImage2D(e.TEXTURE_2D,t,f,p.width,p.height,0,p.data)}else if(a.isDataArrayTexture)if(g){if(_&&n.texStorage3D(e.TEXTURE_2D_ARRAY,y,f,t.width,t.height,t.depth),v)if(a.layerUpdates.size>0){let i=To(t.width,t.height,a.format,a.type);for(let o of a.layerUpdates){let a=t.data.subarray(o*i/t.data.BYTES_PER_ELEMENT,(o+1)*i/t.data.BYTES_PER_ELEMENT);n.texSubImage3D(e.TEXTURE_2D_ARRAY,0,0,0,o,t.width,t.height,1,r,d,a)}a.clearLayerUpdates()}else n.texSubImage3D(e.TEXTURE_2D_ARRAY,0,0,0,0,t.width,t.height,t.depth,r,d,t.data)}else n.texImage3D(e.TEXTURE_2D_ARRAY,0,f,t.width,t.height,t.depth,0,r,d,t.data);else if(a.isData3DTexture)g?(_&&n.texStorage3D(e.TEXTURE_3D,y,f,t.width,t.height,t.depth),v&&n.texSubImage3D(e.TEXTURE_3D,0,0,0,0,t.width,t.height,t.depth,r,d,t.data)):n.texImage3D(e.TEXTURE_3D,0,f,t.width,t.height,t.depth,0,r,d,t.data);else if(a.isFramebufferTexture){if(_)if(g)n.texStorage2D(e.TEXTURE_2D,y,f,t.width,t.height);else{let i=t.width,a=t.height;for(let t=0;t<y;t++)n.texImage2D(e.TEXTURE_2D,t,f,i,a,0,r,d,null),i>>=1,a>>=1}}else if(a.isHTMLTexture){if(`texElementImage2D`in e){let n=e.canvas;if(n.hasAttribute(`layoutsubtree`)||n.setAttribute(`layoutsubtree`,`true`),t.parentNode!==n){n.appendChild(t),b.add(a),n.onpaint=e=>{let t=e.changedElements;for(let e of b)t.includes(e.image)&&(e.needsUpdate=!0)},n.requestPaint();return}if(e.texElementImage2D.length===3)e.texElementImage2D(e.TEXTURE_2D,e.RGBA8,t);else{let n=e.RGBA,r=e.RGBA,i=e.UNSIGNED_BYTE;e.texElementImage2D(e.TEXTURE_2D,0,n,r,i,t)}e.texParameteri(e.TEXTURE_2D,e.TEXTURE_MIN_FILTER,e.LINEAR),e.texParameteri(e.TEXTURE_2D,e.TEXTURE_WRAP_S,e.CLAMP_TO_EDGE),e.texParameteri(e.TEXTURE_2D,e.TEXTURE_WRAP_T,e.CLAMP_TO_EDGE)}}else if(h.length>0){if(g&&_){let t=Ie(h[0]);n.texStorage2D(e.TEXTURE_2D,y,f,t.width,t.height)}for(let t=0,i=h.length;t<i;t++)p=h[t],g?v&&n.texSubImage2D(e.TEXTURE_2D,t,0,0,r,d,p):n.texImage2D(e.TEXTURE_2D,t,f,r,d,p);a.generateMipmaps=!1}else if(g){if(_){let r=Ie(t);n.texStorage2D(e.TEXTURE_2D,y,f,r.width,r.height)}v&&n.texSubImage2D(e.TEXTURE_2D,0,0,0,r,d,t)}else n.texImage2D(e.TEXTURE_2D,0,f,r,d,t);E(a)&&D(s),u.__version=l.version,a.onUpdate&&a.onUpdate(a)}t.__version=a.version}function Se(t,a,o){if(a.image.length!==6)return;let s=ve(t,a),c=a.source;n.bindTexture(e.TEXTURE_CUBE_MAP,t.__webglTexture,e.TEXTURE0+o);let l=r.get(c);if(c.version!==l.__version||s===!0){n.activeTexture(e.TEXTURE0+o);let t=wt.getPrimaries(wt.workingColorSpace),r=a.colorSpace===``?null:wt.getPrimaries(a.colorSpace),u=a.colorSpace===``||t===r?e.NONE:e.BROWSER_DEFAULT_WEBGL;n.pixelStorei(e.UNPACK_FLIP_Y_WEBGL,a.flipY),n.pixelStorei(e.UNPACK_PREMULTIPLY_ALPHA_WEBGL,a.premultiplyAlpha),n.pixelStorei(e.UNPACK_ALIGNMENT,a.unpackAlignment),n.pixelStorei(e.UNPACK_COLORSPACE_CONVERSION_WEBGL,u);let d=a.isCompressedTexture||a.image[0].isCompressedTexture,f=a.image[0]&&a.image[0].isDataTexture,p=[];for(let e=0;e<6;e++)!d&&!f?p[e]=T(a.image[e],!0,i.maxCubemapSize):p[e]=f?a.image[e].image:a.image[e],p[e]=Fe(a,p[e]);let h=p[0],g=m.convert(a.format,a.colorSpace),_=m.convert(a.type),v=k(a.internalFormat,g,_,a.normalized,a.colorSpace),y=a.isVideoTexture!==!0,b=l.__version===void 0||s===!0,x=c.dataReady,S=te(a,h);_e(e.TEXTURE_CUBE_MAP,a);let C;if(d){y&&b&&n.texStorage2D(e.TEXTURE_CUBE_MAP,S,v,h.width,h.height);for(let t=0;t<6;t++){C=p[t].mipmaps;for(let r=0;r<C.length;r++){let i=C[r];a.format===1023?y?x&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,0,0,i.width,i.height,g,_,i.data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,v,i.width,i.height,0,g,_,i.data):g===null?L(`WebGLRenderer: Attempt to load unsupported compressed texture format in .setTextureCube()`):y?x&&n.compressedTexSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,0,0,i.width,i.height,g,i.data):n.compressedTexImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r,v,i.width,i.height,0,i.data)}}}else{if(C=a.mipmaps,y&&b){C.length>0&&S++;let t=Ie(p[0]);n.texStorage2D(e.TEXTURE_CUBE_MAP,S,v,t.width,t.height)}for(let t=0;t<6;t++)if(f){y?x&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,0,0,p[t].width,p[t].height,g,_,p[t].data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,v,p[t].width,p[t].height,0,g,_,p[t].data);for(let r=0;r<C.length;r++){let i=C[r].image[t].image;y?x&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,0,0,i.width,i.height,g,_,i.data):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,v,i.width,i.height,0,g,_,i.data)}}else{y?x&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,0,0,g,_,p[t]):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,0,v,g,_,p[t]);for(let r=0;r<C.length;r++){let i=C[r];y?x&&n.texSubImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,0,0,g,_,i.image[t]):n.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+t,r+1,v,g,_,i.image[t])}}}E(a)&&D(e.TEXTURE_CUBE_MAP),l.__version=c.version,a.onUpdate&&a.onUpdate(a)}t.__version=a.version}function Ce(t,i,a,o,s,c){let l=m.convert(a.format,a.colorSpace),u=m.convert(a.type),d=k(a.internalFormat,l,u,a.normalized,a.colorSpace),f=r.get(i),p=r.get(a);if(p.__renderTarget=i,!f.__hasExternalTextures){let t=Math.max(1,i.width>>c),r=Math.max(1,i.height>>c);s===e.TEXTURE_3D||s===e.TEXTURE_2D_ARRAY?n.texImage3D(s,c,d,t,r,i.depth,0,l,u,null):n.texImage2D(s,c,d,t,r,0,l,u,null)}n.bindFramebuffer(e.FRAMEBUFFER,t),Pe(i)?g.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,o,s,p.__webglTexture,0,Ne(i)):(s===e.TEXTURE_2D||s>=e.TEXTURE_CUBE_MAP_POSITIVE_X&&s<=e.TEXTURE_CUBE_MAP_NEGATIVE_Z)&&e.framebufferTexture2D(e.FRAMEBUFFER,o,s,p.__webglTexture,c),n.bindFramebuffer(e.FRAMEBUFFER,null)}function we(t,n,r){if(e.bindRenderbuffer(e.RENDERBUFFER,t),n.depthBuffer){let i=n.depthTexture,a=i&&i.isDepthTexture?i.type:null,o=A(n.stencilBuffer,a),s=n.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;Pe(n)?g.renderbufferStorageMultisampleEXT(e.RENDERBUFFER,Ne(n),o,n.width,n.height):r?e.renderbufferStorageMultisample(e.RENDERBUFFER,Ne(n),o,n.width,n.height):e.renderbufferStorage(e.RENDERBUFFER,o,n.width,n.height),e.framebufferRenderbuffer(e.FRAMEBUFFER,s,e.RENDERBUFFER,t)}else{let t=n.textures;for(let i=0;i<t.length;i++){let a=t[i],o=m.convert(a.format,a.colorSpace),s=m.convert(a.type),c=k(a.internalFormat,o,s,a.normalized,a.colorSpace);Pe(n)?g.renderbufferStorageMultisampleEXT(e.RENDERBUFFER,Ne(n),c,n.width,n.height):r?e.renderbufferStorageMultisample(e.RENDERBUFFER,Ne(n),c,n.width,n.height):e.renderbufferStorage(e.RENDERBUFFER,c,n.width,n.height)}}e.bindRenderbuffer(e.RENDERBUFFER,null)}function Te(t,i,a){let o=i.isWebGLCubeRenderTarget===!0;if(n.bindFramebuffer(e.FRAMEBUFFER,t),!(i.depthTexture&&i.depthTexture.isDepthTexture))throw Error(`THREE.WebGLTextures: renderTarget.depthTexture must be an instance of THREE.DepthTexture.`);let s=r.get(i.depthTexture);if(s.__renderTarget=i,(!s.__webglTexture||i.depthTexture.image.width!==i.width||i.depthTexture.image.height!==i.height)&&(i.depthTexture.image.width=i.width,i.depthTexture.image.height=i.height,i.depthTexture.needsUpdate=!0),o){if(s.__webglInit===void 0&&(s.__webglInit=!0,i.depthTexture.addEventListener(`dispose`,j)),s.__webglTexture===void 0){s.__webglTexture=e.createTexture(),n.bindTexture(e.TEXTURE_CUBE_MAP,s.__webglTexture),_e(e.TEXTURE_CUBE_MAP,i.depthTexture);let t=m.convert(i.depthTexture.format),r=m.convert(i.depthTexture.type),a;i.depthTexture.format===1026?a=e.DEPTH_COMPONENT24:i.depthTexture.format===1027&&(a=e.DEPTH24_STENCIL8);for(let n=0;n<6;n++)e.texImage2D(e.TEXTURE_CUBE_MAP_POSITIVE_X+n,0,a,i.width,i.height,0,t,r,null)}}else N(i.depthTexture,0);let c=s.__webglTexture,l=Ne(i),u=o?e.TEXTURE_CUBE_MAP_POSITIVE_X+a:e.TEXTURE_2D,d=i.depthTexture.format===1027?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;if(i.depthTexture.format===1026)Pe(i)?g.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,d,u,c,0,l):e.framebufferTexture2D(e.FRAMEBUFFER,d,u,c,0);else if(i.depthTexture.format===1027)Pe(i)?g.framebufferTexture2DMultisampleEXT(e.FRAMEBUFFER,d,u,c,0,l):e.framebufferTexture2D(e.FRAMEBUFFER,d,u,c,0);else throw Error(`THREE.WebGLTextures: Unknown depthTexture format.`)}function Ee(t){let i=r.get(t),a=t.isWebGLCubeRenderTarget===!0;if(i.__boundDepthTexture!==t.depthTexture){let e=t.depthTexture;if(i.__depthDisposeCallback&&i.__depthDisposeCallback(),e){let t=()=>{delete i.__boundDepthTexture,delete i.__depthDisposeCallback,e.removeEventListener(`dispose`,t)};e.addEventListener(`dispose`,t),i.__depthDisposeCallback=t}i.__boundDepthTexture=e}if(t.depthTexture&&!i.__autoAllocateDepthBuffer)if(a)for(let e=0;e<6;e++)Te(i.__webglFramebuffer[e],t,e);else{let e=t.texture.mipmaps;e&&e.length>0?Te(i.__webglFramebuffer[0],t,0):Te(i.__webglFramebuffer,t,0)}else if(a){i.__webglDepthbuffer=[];for(let r=0;r<6;r++)if(n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer[r]),i.__webglDepthbuffer[r]===void 0)i.__webglDepthbuffer[r]=e.createRenderbuffer(),we(i.__webglDepthbuffer[r],t,!1);else{let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,a=i.__webglDepthbuffer[r];e.bindRenderbuffer(e.RENDERBUFFER,a),e.framebufferRenderbuffer(e.FRAMEBUFFER,n,e.RENDERBUFFER,a)}}else{let r=t.texture.mipmaps;if(r&&r.length>0?n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer[0]):n.bindFramebuffer(e.FRAMEBUFFER,i.__webglFramebuffer),i.__webglDepthbuffer===void 0)i.__webglDepthbuffer=e.createRenderbuffer(),we(i.__webglDepthbuffer,t,!1);else{let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,r=i.__webglDepthbuffer;e.bindRenderbuffer(e.RENDERBUFFER,r),e.framebufferRenderbuffer(e.FRAMEBUFFER,n,e.RENDERBUFFER,r)}}n.bindFramebuffer(e.FRAMEBUFFER,null)}function De(t,n,i){let a=r.get(t);n!==void 0&&Ce(a.__webglFramebuffer,t,t.texture,e.COLOR_ATTACHMENT0,e.TEXTURE_2D,0),i!==void 0&&Ee(t)}function Oe(t){let i=t.texture,a=r.get(t),o=r.get(i);t.addEventListener(`dispose`,M);let s=t.textures,c=t.isWebGLCubeRenderTarget===!0,l=s.length>1;if(l||(o.__webglTexture===void 0&&(o.__webglTexture=e.createTexture()),o.__version=i.version,h.memory.textures++),c){a.__webglFramebuffer=[];for(let t=0;t<6;t++)if(i.mipmaps&&i.mipmaps.length>0){a.__webglFramebuffer[t]=[];for(let n=0;n<i.mipmaps.length;n++)a.__webglFramebuffer[t][n]=e.createFramebuffer()}else a.__webglFramebuffer[t]=e.createFramebuffer()}else{if(i.mipmaps&&i.mipmaps.length>0){a.__webglFramebuffer=[];for(let t=0;t<i.mipmaps.length;t++)a.__webglFramebuffer[t]=e.createFramebuffer()}else a.__webglFramebuffer=e.createFramebuffer();if(l)for(let t=0,n=s.length;t<n;t++){let n=r.get(s[t]);n.__webglTexture===void 0&&(n.__webglTexture=e.createTexture(),h.memory.textures++)}if(t.samples>0&&Pe(t)===!1){a.__webglMultisampledFramebuffer=e.createFramebuffer(),a.__webglColorRenderbuffer=[],n.bindFramebuffer(e.FRAMEBUFFER,a.__webglMultisampledFramebuffer);for(let n=0;n<s.length;n++){let r=s[n];a.__webglColorRenderbuffer[n]=e.createRenderbuffer(),e.bindRenderbuffer(e.RENDERBUFFER,a.__webglColorRenderbuffer[n]);let i=m.convert(r.format,r.colorSpace),o=m.convert(r.type),c=k(r.internalFormat,i,o,r.normalized,r.colorSpace,t.isXRRenderTarget===!0),l=Ne(t);e.renderbufferStorageMultisample(e.RENDERBUFFER,l,c,t.width,t.height),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+n,e.RENDERBUFFER,a.__webglColorRenderbuffer[n])}e.bindRenderbuffer(e.RENDERBUFFER,null),t.depthBuffer&&(a.__webglDepthRenderbuffer=e.createRenderbuffer(),we(a.__webglDepthRenderbuffer,t,!0)),n.bindFramebuffer(e.FRAMEBUFFER,null)}}if(c){n.bindTexture(e.TEXTURE_CUBE_MAP,o.__webglTexture),_e(e.TEXTURE_CUBE_MAP,i);for(let n=0;n<6;n++)if(i.mipmaps&&i.mipmaps.length>0)for(let r=0;r<i.mipmaps.length;r++)Ce(a.__webglFramebuffer[n][r],t,i,e.COLOR_ATTACHMENT0,e.TEXTURE_CUBE_MAP_POSITIVE_X+n,r);else Ce(a.__webglFramebuffer[n],t,i,e.COLOR_ATTACHMENT0,e.TEXTURE_CUBE_MAP_POSITIVE_X+n,0);E(i)&&D(e.TEXTURE_CUBE_MAP),n.unbindTexture()}else if(l){for(let i=0,o=s.length;i<o;i++){let o=s[i],c=r.get(o),l=e.TEXTURE_2D;(t.isWebGL3DRenderTarget||t.isWebGLArrayRenderTarget)&&(l=t.isWebGL3DRenderTarget?e.TEXTURE_3D:e.TEXTURE_2D_ARRAY),n.bindTexture(l,c.__webglTexture),_e(l,o),Ce(a.__webglFramebuffer,t,o,e.COLOR_ATTACHMENT0+i,l,0),E(o)&&D(l)}n.unbindTexture()}else{let r=e.TEXTURE_2D;if((t.isWebGL3DRenderTarget||t.isWebGLArrayRenderTarget)&&(r=t.isWebGL3DRenderTarget?e.TEXTURE_3D:e.TEXTURE_2D_ARRAY),n.bindTexture(r,o.__webglTexture),_e(r,i),i.mipmaps&&i.mipmaps.length>0)for(let n=0;n<i.mipmaps.length;n++)Ce(a.__webglFramebuffer[n],t,i,e.COLOR_ATTACHMENT0,r,n);else Ce(a.__webglFramebuffer,t,i,e.COLOR_ATTACHMENT0,r,0);E(i)&&D(r),n.unbindTexture()}t.depthBuffer&&Ee(t)}function ke(e){let t=e.textures;for(let i=0,a=t.length;i<a;i++){let a=t[i];if(E(a)){let t=O(e),i=r.get(a).__webglTexture;n.bindTexture(t,i),D(t),n.unbindTexture()}}}let Ae=[],je=[];function Me(t){if(t.samples>0){if(Pe(t)===!1){let i=t.textures,a=t.width,o=t.height,s=e.COLOR_BUFFER_BIT,c=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT,l=r.get(t),u=i.length>1;if(u)for(let t=0;t<i.length;t++)n.bindFramebuffer(e.FRAMEBUFFER,l.__webglMultisampledFramebuffer),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.RENDERBUFFER,null),n.bindFramebuffer(e.FRAMEBUFFER,l.__webglFramebuffer),e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.TEXTURE_2D,null,0);n.bindFramebuffer(e.READ_FRAMEBUFFER,l.__webglMultisampledFramebuffer);let d=t.texture.mipmaps;d&&d.length>0?n.bindFramebuffer(e.DRAW_FRAMEBUFFER,l.__webglFramebuffer[0]):n.bindFramebuffer(e.DRAW_FRAMEBUFFER,l.__webglFramebuffer);for(let n=0;n<i.length;n++){if(t.resolveDepthBuffer&&(t.depthBuffer&&(s|=e.DEPTH_BUFFER_BIT),t.stencilBuffer&&t.resolveStencilBuffer&&(s|=e.STENCIL_BUFFER_BIT)),u){e.framebufferRenderbuffer(e.READ_FRAMEBUFFER,e.COLOR_ATTACHMENT0,e.RENDERBUFFER,l.__webglColorRenderbuffer[n]);let t=r.get(i[n]).__webglTexture;e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0,e.TEXTURE_2D,t,0)}e.blitFramebuffer(0,0,a,o,0,0,a,o,s,e.NEAREST),_===!0&&(Ae.length=0,je.length=0,Ae.push(e.COLOR_ATTACHMENT0+n),t.depthBuffer&&t.resolveDepthBuffer===!1&&(Ae.push(c),je.push(c),e.invalidateFramebuffer(e.DRAW_FRAMEBUFFER,je)),e.invalidateFramebuffer(e.READ_FRAMEBUFFER,Ae))}if(n.bindFramebuffer(e.READ_FRAMEBUFFER,null),n.bindFramebuffer(e.DRAW_FRAMEBUFFER,null),u)for(let t=0;t<i.length;t++){n.bindFramebuffer(e.FRAMEBUFFER,l.__webglMultisampledFramebuffer),e.framebufferRenderbuffer(e.FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.RENDERBUFFER,l.__webglColorRenderbuffer[t]);let a=r.get(i[t]).__webglTexture;n.bindFramebuffer(e.FRAMEBUFFER,l.__webglFramebuffer),e.framebufferTexture2D(e.DRAW_FRAMEBUFFER,e.COLOR_ATTACHMENT0+t,e.TEXTURE_2D,a,0)}n.bindFramebuffer(e.DRAW_FRAMEBUFFER,l.__webglMultisampledFramebuffer)}else if(t.depthBuffer&&t.resolveDepthBuffer===!1&&_){let n=t.stencilBuffer?e.DEPTH_STENCIL_ATTACHMENT:e.DEPTH_ATTACHMENT;e.invalidateFramebuffer(e.DRAW_FRAMEBUFFER,[n])}}}function Ne(e){return Math.min(i.maxSamples,e.samples)}function Pe(e){let n=r.get(e);return e.samples>0&&t.has(`WEBGL_multisampled_render_to_texture`)===!0&&n.__useRenderToTexture!==!1}function P(e){let t=h.render.frame;y.get(e)!==t&&(y.set(e,t),e.update())}function Fe(e,t){let n=e.colorSpace,r=e.format,i=e.type;return e.isCompressedTexture===!0||e.isVideoTexture===!0||n!==`srgb-linear`&&n!==``&&(wt.getTransfer(n)===`srgb`?(r!==1023||i!==1009)&&L(`WebGLTextures: sRGB encoded textures have to use RGBAFormat and UnsignedByteType.`):R(`WebGLTextures: Unsupported texture color space:`,n)),t}function Ie(e){return typeof HTMLImageElement<`u`&&e instanceof HTMLImageElement?(v.width=e.naturalWidth||e.width,v.height=e.naturalHeight||e.height):typeof VideoFrame<`u`&&e instanceof VideoFrame?(v.width=e.displayWidth,v.height=e.displayHeight):(v.width=e.width,v.height=e.height),v}this.allocateTextureUnit=le,this.resetTextureUnits=oe,this.getTextureUnits=se,this.setTextureUnits=ce,this.setTexture2D=N,this.setTexture2DArray=de,this.setTexture3D=fe,this.setTextureCube=pe,this.rebindTextures=De,this.setupRenderTarget=Oe,this.updateRenderTargetMipmap=ke,this.updateMultisampleRenderTarget=Me,this.setupDepthRenderbuffer=Ee,this.setupFrameBufferTexture=Ce,this.useMultisampledRTT=Pe,this.isReversedDepthBuffer=function(){return n.buffers.depth.getReversed()}}function Al(e,t){function n(n,r=``){let i,a=wt.getTransfer(r);if(n===1009)return e.UNSIGNED_BYTE;if(n===1017)return e.UNSIGNED_SHORT_4_4_4_4;if(n===1018)return e.UNSIGNED_SHORT_5_5_5_1;if(n===35902)return e.UNSIGNED_INT_5_9_9_9_REV;if(n===35899)return e.UNSIGNED_INT_10F_11F_11F_REV;if(n===1010)return e.BYTE;if(n===1011)return e.SHORT;if(n===1012)return e.UNSIGNED_SHORT;if(n===1013)return e.INT;if(n===1014)return e.UNSIGNED_INT;if(n===1015)return e.FLOAT;if(n===1016)return e.HALF_FLOAT;if(n===1021)return e.ALPHA;if(n===1022)return e.RGB;if(n===1023)return e.RGBA;if(n===1026)return e.DEPTH_COMPONENT;if(n===1027)return e.DEPTH_STENCIL;if(n===1028)return e.RED;if(n===1029)return e.RED_INTEGER;if(n===1030)return e.RG;if(n===1031)return e.RG_INTEGER;if(n===1033)return e.RGBA_INTEGER;if(n===33776||n===33777||n===33778||n===33779)if(a===`srgb`)if(i=t.get(`WEBGL_compressed_texture_s3tc_srgb`),i!==null){if(n===33776)return i.COMPRESSED_SRGB_S3TC_DXT1_EXT;if(n===33777)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT1_EXT;if(n===33778)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT3_EXT;if(n===33779)return i.COMPRESSED_SRGB_ALPHA_S3TC_DXT5_EXT}else return null;else if(i=t.get(`WEBGL_compressed_texture_s3tc`),i!==null){if(n===33776)return i.COMPRESSED_RGB_S3TC_DXT1_EXT;if(n===33777)return i.COMPRESSED_RGBA_S3TC_DXT1_EXT;if(n===33778)return i.COMPRESSED_RGBA_S3TC_DXT3_EXT;if(n===33779)return i.COMPRESSED_RGBA_S3TC_DXT5_EXT}else return null;if(n===35840||n===35841||n===35842||n===35843)if(i=t.get(`WEBGL_compressed_texture_pvrtc`),i!==null){if(n===35840)return i.COMPRESSED_RGB_PVRTC_4BPPV1_IMG;if(n===35841)return i.COMPRESSED_RGB_PVRTC_2BPPV1_IMG;if(n===35842)return i.COMPRESSED_RGBA_PVRTC_4BPPV1_IMG;if(n===35843)return i.COMPRESSED_RGBA_PVRTC_2BPPV1_IMG}else return null;if(n===36196||n===37492||n===37496||n===37488||n===37489||n===37490||n===37491)if(i=t.get(`WEBGL_compressed_texture_etc`),i!==null){if(n===36196||n===37492)return a===`srgb`?i.COMPRESSED_SRGB8_ETC2:i.COMPRESSED_RGB8_ETC2;if(n===37496)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ETC2_EAC:i.COMPRESSED_RGBA8_ETC2_EAC;if(n===37488)return i.COMPRESSED_R11_EAC;if(n===37489)return i.COMPRESSED_SIGNED_R11_EAC;if(n===37490)return i.COMPRESSED_RG11_EAC;if(n===37491)return i.COMPRESSED_SIGNED_RG11_EAC}else return null;if(n===37808||n===37809||n===37810||n===37811||n===37812||n===37813||n===37814||n===37815||n===37816||n===37817||n===37818||n===37819||n===37820||n===37821)if(i=t.get(`WEBGL_compressed_texture_astc`),i!==null){if(n===37808)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_4x4_KHR:i.COMPRESSED_RGBA_ASTC_4x4_KHR;if(n===37809)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_5x4_KHR:i.COMPRESSED_RGBA_ASTC_5x4_KHR;if(n===37810)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_5x5_KHR:i.COMPRESSED_RGBA_ASTC_5x5_KHR;if(n===37811)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_6x5_KHR:i.COMPRESSED_RGBA_ASTC_6x5_KHR;if(n===37812)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_6x6_KHR:i.COMPRESSED_RGBA_ASTC_6x6_KHR;if(n===37813)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x5_KHR:i.COMPRESSED_RGBA_ASTC_8x5_KHR;if(n===37814)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x6_KHR:i.COMPRESSED_RGBA_ASTC_8x6_KHR;if(n===37815)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_8x8_KHR:i.COMPRESSED_RGBA_ASTC_8x8_KHR;if(n===37816)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x5_KHR:i.COMPRESSED_RGBA_ASTC_10x5_KHR;if(n===37817)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x6_KHR:i.COMPRESSED_RGBA_ASTC_10x6_KHR;if(n===37818)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x8_KHR:i.COMPRESSED_RGBA_ASTC_10x8_KHR;if(n===37819)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_10x10_KHR:i.COMPRESSED_RGBA_ASTC_10x10_KHR;if(n===37820)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_12x10_KHR:i.COMPRESSED_RGBA_ASTC_12x10_KHR;if(n===37821)return a===`srgb`?i.COMPRESSED_SRGB8_ALPHA8_ASTC_12x12_KHR:i.COMPRESSED_RGBA_ASTC_12x12_KHR}else return null;if(n===36492||n===36494||n===36495)if(i=t.get(`EXT_texture_compression_bptc`),i!==null){if(n===36492)return a===`srgb`?i.COMPRESSED_SRGB_ALPHA_BPTC_UNORM_EXT:i.COMPRESSED_RGBA_BPTC_UNORM_EXT;if(n===36494)return i.COMPRESSED_RGB_BPTC_SIGNED_FLOAT_EXT;if(n===36495)return i.COMPRESSED_RGB_BPTC_UNSIGNED_FLOAT_EXT}else return null;if(n===36283||n===36284||n===36285||n===36286)if(i=t.get(`EXT_texture_compression_rgtc`),i!==null){if(n===36283)return i.COMPRESSED_RED_RGTC1_EXT;if(n===36284)return i.COMPRESSED_SIGNED_RED_RGTC1_EXT;if(n===36285)return i.COMPRESSED_RED_GREEN_RGTC2_EXT;if(n===36286)return i.COMPRESSED_SIGNED_RED_GREEN_RGTC2_EXT}else return null;return n===1020?e.UNSIGNED_INT_24_8:e[n]===void 0?null:e[n]}return{convert:n}}var jl=`
void main() {

	gl_Position = vec4( position, 1.0 );

}`,Ml=`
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

}`,Nl=class{constructor(){this.texture=null,this.mesh=null,this.depthNear=0,this.depthFar=0}init(e,t){if(this.texture===null){let n=new bi(e.texture);(e.depthNear!==t.depthNear||e.depthFar!==t.depthFar)&&(this.depthNear=e.depthNear,this.depthFar=e.depthFar),this.texture=n}}getMesh(e){if(this.texture!==null&&this.mesh===null){let t=e.cameras[0].viewport,n=new ya({vertexShader:jl,fragmentShader:Ml,uniforms:{depthColor:{value:this.texture},depthWidth:{value:t.z},depthHeight:{value:t.w}}});this.mesh=new Kr(new ua(20,20),n)}return this.mesh}reset(){this.texture=null,this.mesh=null}getDepthTexture(){return this.texture}},Pl=class extends ct{constructor(e,t){super();let n=this,r=null,i=1,a=null,o=`local-floor`,s=1,c=null,l=null,u=null,d=null,f=null,p=null,h=typeof XRWebGLBinding<`u`,g=new Nl,_={},v=t.getContextAttributes(),b=null,x=null,S=[],C=[],T=new B,E=null,D=new $a;D.viewport=new Ft;let O=new $a;O.viewport=new Ft;let te=[D,O],j=new fo,M=null,ne=null;this.cameraAutoUpdate=!0,this.enabled=!1,this.isPresenting=!1,this.getController=function(e){let t=S[e];return t===void 0&&(t=new gn,S[e]=t),t.getTargetRaySpace()},this.getControllerGrip=function(e){let t=S[e];return t===void 0&&(t=new gn,S[e]=t),t.getGripSpace()},this.getHand=function(e){let t=S[e];return t===void 0&&(t=new gn,S[e]=t),t.getHandSpace()};function re(e){let t=C.indexOf(e.inputSource);if(t===-1)return;let n=S[t];n!==void 0&&(n.update(e.inputSource,e.frame,c||a),n.dispatchEvent({type:e.type,data:e.inputSource}))}function ie(){r.removeEventListener(`select`,re),r.removeEventListener(`selectstart`,re),r.removeEventListener(`selectend`,re),r.removeEventListener(`squeeze`,re),r.removeEventListener(`squeezestart`,re),r.removeEventListener(`squeezeend`,re),r.removeEventListener(`end`,ie),r.removeEventListener(`inputsourceschange`,ae);for(let e=0;e<S.length;e++){let t=C[e];t!==null&&(C[e]=null,S[e].disconnect(t))}M=null,ne=null,g.reset();for(let e in _)delete _[e];e.setRenderTarget(b),f=null,d=null,u=null,r=null,x=null,fe.stop(),n.isPresenting=!1,e.setPixelRatio(E),e.setSize(T.width,T.height,!1),n.dispatchEvent({type:`sessionend`})}this.setFramebufferScaleFactor=function(e){i=e,n.isPresenting===!0&&L(`WebXRManager: Cannot change framebuffer scale while presenting.`)},this.setReferenceSpaceType=function(e){o=e,n.isPresenting===!0&&L(`WebXRManager: Cannot change reference space type while presenting.`)},this.getReferenceSpace=function(){return c||a},this.setReferenceSpace=function(e){c=e},this.getBaseLayer=function(){return d===null?f:d},this.getBinding=function(){return u===null&&h&&(u=new XRWebGLBinding(r,t)),u},this.getFrame=function(){return p},this.getSession=function(){return r},this.setSession=async function(l){if(r=l,r!==null){if(b=e.getRenderTarget(),r.addEventListener(`select`,re),r.addEventListener(`selectstart`,re),r.addEventListener(`selectend`,re),r.addEventListener(`squeeze`,re),r.addEventListener(`squeezestart`,re),r.addEventListener(`squeezeend`,re),r.addEventListener(`end`,ie),r.addEventListener(`inputsourceschange`,ae),v.xrCompatible!==!0&&await t.makeXRCompatible(),E=e.getPixelRatio(),e.getSize(T),h&&`createProjectionLayer`in XRWebGLBinding.prototype){let n=null,a=null,o=null;v.depth&&(o=v.stencil?t.DEPTH24_STENCIL8:t.DEPTH_COMPONENT24,n=v.stencil?ee:A,a=v.stencil?w:y);let s={colorFormat:t.RGBA8,depthFormat:o,scaleFactor:i};u=this.getBinding(),d=u.createProjectionLayer(s),r.updateRenderState({layers:[d]}),e.setPixelRatio(1),e.setSize(d.textureWidth,d.textureHeight,!1),x=new Lt(d.textureWidth,d.textureHeight,{format:k,type:m,depthTexture:new vi(d.textureWidth,d.textureHeight,a,void 0,void 0,void 0,void 0,void 0,void 0,n),stencilBuffer:v.stencil,colorSpace:e.outputColorSpace,samples:v.antialias?4:0,resolveDepthBuffer:d.ignoreDepthValues===!1,resolveStencilBuffer:d.ignoreDepthValues===!1})}else{let n={antialias:v.antialias,alpha:!0,depth:v.depth,stencil:v.stencil,framebufferScaleFactor:i};f=new XRWebGLLayer(r,t,n),r.updateRenderState({baseLayer:f}),e.setPixelRatio(1),e.setSize(f.framebufferWidth,f.framebufferHeight,!1),x=new Lt(f.framebufferWidth,f.framebufferHeight,{format:k,type:m,colorSpace:e.outputColorSpace,stencilBuffer:v.stencil,resolveDepthBuffer:f.ignoreDepthValues===!1,resolveStencilBuffer:f.ignoreDepthValues===!1})}x.isXRRenderTarget=!0,this.setFoveation(s),c=null,a=await r.requestReferenceSpace(o),fe.setContext(r),fe.start(),n.isPresenting=!0,n.dispatchEvent({type:`sessionstart`})}},this.getEnvironmentBlendMode=function(){if(r!==null)return r.environmentBlendMode},this.getDepthTexture=function(){return g.getDepthTexture()};function ae(e){for(let t=0;t<e.removed.length;t++){let n=e.removed[t],r=C.indexOf(n);r>=0&&(C[r]=null,S[r].disconnect(n))}for(let t=0;t<e.added.length;t++){let n=e.added[t],r=C.indexOf(n);if(r===-1){for(let e=0;e<S.length;e++)if(e>=C.length){C.push(n),r=e;break}else if(C[e]===null){C[e]=n,r=e;break}if(r===-1)break}let i=S[r];i&&i.connect(n)}}let oe=new V,se=new V;function ce(e,t,n){oe.setFromMatrixPosition(t.matrixWorld),se.setFromMatrixPosition(n.matrixWorld);let r=oe.distanceTo(se),i=t.projectionMatrix.elements,a=n.projectionMatrix.elements,o=i[14]/(i[10]-1),s=i[14]/(i[10]+1),c=(i[9]+1)/i[5],l=(i[9]-1)/i[5],u=(i[8]-1)/i[0],d=(a[8]+1)/a[0],f=o*u,p=o*d,m=r/(-u+d),h=m*-u;if(t.matrixWorld.decompose(e.position,e.quaternion,e.scale),e.translateX(h),e.translateZ(m),e.matrixWorld.compose(e.position,e.quaternion,e.scale),e.matrixWorldInverse.copy(e.matrixWorld).invert(),i[10]===-1)e.projectionMatrix.copy(t.projectionMatrix),e.projectionMatrixInverse.copy(t.projectionMatrixInverse);else{let t=o+m,n=s+m,i=f-h,a=p+(r-h),u=c*s/n*t,d=l*s/n*t;e.projectionMatrix.makePerspective(i,a,u,d,t,n),e.projectionMatrixInverse.copy(e.projectionMatrix).invert()}}function le(e,t){t===null?e.matrixWorld.copy(e.matrix):e.matrixWorld.multiplyMatrices(t.matrixWorld,e.matrix),e.matrixWorldInverse.copy(e.matrixWorld).invert()}this.updateCamera=function(e){if(r===null)return;let t=e.near,n=e.far;g.texture!==null&&(g.depthNear>0&&(t=g.depthNear),g.depthFar>0&&(n=g.depthFar)),j.near=O.near=D.near=t,j.far=O.far=D.far=n,(M!==j.near||ne!==j.far)&&(r.updateRenderState({depthNear:j.near,depthFar:j.far}),M=j.near,ne=j.far),j.layers.mask=e.layers.mask|6,D.layers.mask=j.layers.mask&-5,O.layers.mask=j.layers.mask&-3;let i=e.parent,a=j.cameras;le(j,i);for(let e=0;e<a.length;e++)le(a[e],i);a.length===2?ce(j,D,O):j.projectionMatrix.copy(D.projectionMatrix),ue(e,j,i)};function ue(e,t,n){n===null?e.matrix.copy(t.matrixWorld):(e.matrix.copy(n.matrixWorld),e.matrix.invert(),e.matrix.multiply(t.matrixWorld)),e.matrix.decompose(e.position,e.quaternion,e.scale),e.updateMatrixWorld(!0),e.projectionMatrix.copy(t.projectionMatrix),e.projectionMatrixInverse.copy(t.projectionMatrixInverse),e.isPerspectiveCamera&&(e.fov=dt*2*Math.atan(1/e.projectionMatrix.elements[5]),e.zoom=1)}this.getCamera=function(){return j},this.getFoveation=function(){if(!(d===null&&f===null))return s},this.setFoveation=function(e){s=e,d!==null&&(d.fixedFoveation=e),f!==null&&f.fixedFoveation!==void 0&&(f.fixedFoveation=e)},this.hasDepthSensing=function(){return g.texture!==null},this.getDepthSensingMesh=function(){return g.getMesh(j)},this.getCameraTexture=function(e){return _[e]};let N=null;function de(t,i){if(l=i.getViewerPose(c||a),p=i,l!==null){let t=l.views;f!==null&&(e.setRenderTargetFramebuffer(x,f.framebuffer),e.setRenderTarget(x));let i=!1;t.length!==j.cameras.length&&(j.cameras.length=0,i=!0);for(let n=0;n<t.length;n++){let r=t[n],a=null;if(f!==null)a=f.getViewport(r);else{let t=u.getViewSubImage(d,r);a=t.viewport,n===0&&(e.setRenderTargetTextures(x,t.colorTexture,t.depthStencilTexture),e.setRenderTarget(x))}let o=te[n];o===void 0&&(o=new $a,o.layers.enable(n),o.viewport=new Ft,te[n]=o),o.matrix.fromArray(r.transform.matrix),o.matrix.decompose(o.position,o.quaternion,o.scale),o.projectionMatrix.fromArray(r.projectionMatrix),o.projectionMatrixInverse.copy(o.projectionMatrix).invert(),o.viewport.set(a.x,a.y,a.width,a.height),n===0&&(j.matrix.copy(o.matrix),j.matrix.decompose(j.position,j.quaternion,j.scale)),i===!0&&j.cameras.push(o)}let a=r.enabledFeatures;if(a&&a.includes(`depth-sensing`)&&r.depthUsage==`gpu-optimized`&&h){u=n.getBinding();let e=u.getDepthInformation(t[0]);e&&e.isValid&&e.texture&&g.init(e,r.renderState)}if(a&&a.includes(`camera-access`)&&h){e.state.unbindTexture(),u=n.getBinding();for(let e=0;e<t.length;e++){let n=t[e].camera;if(n){let e=_[n];e||(e=new bi,_[n]=e);let t=u.getCameraImage(n);e.sourceTexture=t}}}}for(let e=0;e<S.length;e++){let t=C[e],n=S[e];t!==null&&n!==void 0&&n.update(t,i,c||a)}N&&N(t,i),i.detectedPlanes&&n.dispatchEvent({type:`planesdetected`,data:i}),p=null}let fe=new Do;fe.setAnimationLoop(de),this.setAnimationLoop=function(e){N=e},this.dispose=function(){}}},Fl=new U,Il=new H;Il.set(-1,0,0,0,1,0,0,0,1);function Ll(e,t){function n(e,t){e.matrixAutoUpdate===!0&&e.updateMatrix(),t.value.copy(e.matrix)}function r(t,n){n.color.getRGB(t.fogColor.value,ha(e)),n.isFog?(t.fogNear.value=n.near,t.fogFar.value=n.far):n.isFogExp2&&(t.fogDensity.value=n.density)}function i(e,t,n,r,i){t.isNodeMaterial?t.uniformsNeedUpdate=!1:t.isMeshBasicMaterial?a(e,t):t.isMeshLambertMaterial?(a(e,t),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)):t.isMeshToonMaterial?(a(e,t),d(e,t)):t.isMeshPhongMaterial?(a(e,t),u(e,t),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)):t.isMeshStandardMaterial?(a(e,t),f(e,t),t.isMeshPhysicalMaterial&&p(e,t,i)):t.isMeshMatcapMaterial?(a(e,t),m(e,t)):t.isMeshDepthMaterial?a(e,t):t.isMeshDistanceMaterial?(a(e,t),h(e,t)):t.isMeshNormalMaterial?a(e,t):t.isLineBasicMaterial?(o(e,t),t.isLineDashedMaterial&&s(e,t)):t.isPointsMaterial?c(e,t,n,r):t.isSpriteMaterial?l(e,t):t.isShadowMaterial?(e.color.value.copy(t.color),e.opacity.value=t.opacity):t.isShaderMaterial&&(t.uniformsNeedUpdate=!1)}function a(e,r){e.opacity.value=r.opacity,r.color&&e.diffuse.value.copy(r.color),r.emissive&&e.emissive.value.copy(r.emissive).multiplyScalar(r.emissiveIntensity),r.map&&(e.map.value=r.map,n(r.map,e.mapTransform)),r.alphaMap&&(e.alphaMap.value=r.alphaMap,n(r.alphaMap,e.alphaMapTransform)),r.bumpMap&&(e.bumpMap.value=r.bumpMap,n(r.bumpMap,e.bumpMapTransform),e.bumpScale.value=r.bumpScale,r.side===1&&(e.bumpScale.value*=-1)),r.normalMap&&(e.normalMap.value=r.normalMap,n(r.normalMap,e.normalMapTransform),e.normalScale.value.copy(r.normalScale),r.side===1&&e.normalScale.value.negate()),r.displacementMap&&(e.displacementMap.value=r.displacementMap,n(r.displacementMap,e.displacementMapTransform),e.displacementScale.value=r.displacementScale,e.displacementBias.value=r.displacementBias),r.emissiveMap&&(e.emissiveMap.value=r.emissiveMap,n(r.emissiveMap,e.emissiveMapTransform)),r.specularMap&&(e.specularMap.value=r.specularMap,n(r.specularMap,e.specularMapTransform)),r.alphaTest>0&&(e.alphaTest.value=r.alphaTest);let i=t.get(r),a=i.envMap,o=i.envMapRotation;a&&(e.envMap.value=a,e.envMapRotation.value.setFromMatrix4(Fl.makeRotationFromEuler(o)).transpose(),a.isCubeTexture&&a.isRenderTargetTexture===!1&&e.envMapRotation.value.premultiply(Il),e.reflectivity.value=r.reflectivity,e.ior.value=r.ior,e.refractionRatio.value=r.refractionRatio),r.lightMap&&(e.lightMap.value=r.lightMap,e.lightMapIntensity.value=r.lightMapIntensity,n(r.lightMap,e.lightMapTransform)),r.aoMap&&(e.aoMap.value=r.aoMap,e.aoMapIntensity.value=r.aoMapIntensity,n(r.aoMap,e.aoMapTransform))}function o(e,t){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,t.map&&(e.map.value=t.map,n(t.map,e.mapTransform))}function s(e,t){e.dashSize.value=t.dashSize,e.totalSize.value=t.dashSize+t.gapSize,e.scale.value=t.scale}function c(e,t,r,i){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,e.size.value=t.size*r,e.scale.value=i*.5,t.map&&(e.map.value=t.map,n(t.map,e.uvTransform)),t.alphaMap&&(e.alphaMap.value=t.alphaMap,n(t.alphaMap,e.alphaMapTransform)),t.alphaTest>0&&(e.alphaTest.value=t.alphaTest)}function l(e,t){e.diffuse.value.copy(t.color),e.opacity.value=t.opacity,e.rotation.value=t.rotation,t.map&&(e.map.value=t.map,n(t.map,e.mapTransform)),t.alphaMap&&(e.alphaMap.value=t.alphaMap,n(t.alphaMap,e.alphaMapTransform)),t.alphaTest>0&&(e.alphaTest.value=t.alphaTest)}function u(e,t){e.specular.value.copy(t.specular),e.shininess.value=Math.max(t.shininess,1e-4)}function d(e,t){t.gradientMap&&(e.gradientMap.value=t.gradientMap)}function f(e,t){e.metalness.value=t.metalness,t.metalnessMap&&(e.metalnessMap.value=t.metalnessMap,n(t.metalnessMap,e.metalnessMapTransform)),e.roughness.value=t.roughness,t.roughnessMap&&(e.roughnessMap.value=t.roughnessMap,n(t.roughnessMap,e.roughnessMapTransform)),t.envMap&&(e.envMapIntensity.value=t.envMapIntensity)}function p(e,t,r){e.ior.value=t.ior,t.sheen>0&&(e.sheenColor.value.copy(t.sheenColor).multiplyScalar(t.sheen),e.sheenRoughness.value=t.sheenRoughness,t.sheenColorMap&&(e.sheenColorMap.value=t.sheenColorMap,n(t.sheenColorMap,e.sheenColorMapTransform)),t.sheenRoughnessMap&&(e.sheenRoughnessMap.value=t.sheenRoughnessMap,n(t.sheenRoughnessMap,e.sheenRoughnessMapTransform))),t.clearcoat>0&&(e.clearcoat.value=t.clearcoat,e.clearcoatRoughness.value=t.clearcoatRoughness,t.clearcoatMap&&(e.clearcoatMap.value=t.clearcoatMap,n(t.clearcoatMap,e.clearcoatMapTransform)),t.clearcoatRoughnessMap&&(e.clearcoatRoughnessMap.value=t.clearcoatRoughnessMap,n(t.clearcoatRoughnessMap,e.clearcoatRoughnessMapTransform)),t.clearcoatNormalMap&&(e.clearcoatNormalMap.value=t.clearcoatNormalMap,n(t.clearcoatNormalMap,e.clearcoatNormalMapTransform),e.clearcoatNormalScale.value.copy(t.clearcoatNormalScale),t.side===1&&e.clearcoatNormalScale.value.negate())),t.dispersion>0&&(e.dispersion.value=t.dispersion),t.iridescence>0&&(e.iridescence.value=t.iridescence,e.iridescenceIOR.value=t.iridescenceIOR,e.iridescenceThicknessMinimum.value=t.iridescenceThicknessRange[0],e.iridescenceThicknessMaximum.value=t.iridescenceThicknessRange[1],t.iridescenceMap&&(e.iridescenceMap.value=t.iridescenceMap,n(t.iridescenceMap,e.iridescenceMapTransform)),t.iridescenceThicknessMap&&(e.iridescenceThicknessMap.value=t.iridescenceThicknessMap,n(t.iridescenceThicknessMap,e.iridescenceThicknessMapTransform))),t.transmission>0&&(e.transmission.value=t.transmission,e.transmissionSamplerMap.value=r.texture,e.transmissionSamplerSize.value.set(r.width,r.height),t.transmissionMap&&(e.transmissionMap.value=t.transmissionMap,n(t.transmissionMap,e.transmissionMapTransform)),e.thickness.value=t.thickness,t.thicknessMap&&(e.thicknessMap.value=t.thicknessMap,n(t.thicknessMap,e.thicknessMapTransform)),e.attenuationDistance.value=t.attenuationDistance,e.attenuationColor.value.copy(t.attenuationColor)),t.anisotropy>0&&(e.anisotropyVector.value.set(t.anisotropy*Math.cos(t.anisotropyRotation),t.anisotropy*Math.sin(t.anisotropyRotation)),t.anisotropyMap&&(e.anisotropyMap.value=t.anisotropyMap,n(t.anisotropyMap,e.anisotropyMapTransform))),e.specularIntensity.value=t.specularIntensity,e.specularColor.value.copy(t.specularColor),t.specularColorMap&&(e.specularColorMap.value=t.specularColorMap,n(t.specularColorMap,e.specularColorMapTransform)),t.specularIntensityMap&&(e.specularIntensityMap.value=t.specularIntensityMap,n(t.specularIntensityMap,e.specularIntensityMapTransform))}function m(e,t){t.matcap&&(e.matcap.value=t.matcap)}function h(e,n){let r=t.get(n).light;e.referencePosition.value.setFromMatrixPosition(r.matrixWorld),e.nearDistance.value=r.shadow.camera.near,e.farDistance.value=r.shadow.camera.far}return{refreshFogUniforms:r,refreshMaterialUniforms:i}}function Rl(e,t,n,r){let i={},a={},o=[],s=e.getParameter(e.MAX_UNIFORM_BUFFER_BINDINGS);function c(e,t){let n=t.program;r.uniformBlockBinding(e,n)}function l(e,n){let o=i[e.id];o===void 0&&(g(e),o=u(e),i[e.id]=o,e.addEventListener(`dispose`,v));let s=n.program;r.updateUBOMapping(e,s);let c=t.render.frame;a[e.id]!==c&&(f(e),a[e.id]=c)}function u(t){let n=d();t.__bindingPointIndex=n;let r=e.createBuffer(),i=t.__size,a=t.usage;return e.bindBuffer(e.UNIFORM_BUFFER,r),e.bufferData(e.UNIFORM_BUFFER,i,a),e.bindBuffer(e.UNIFORM_BUFFER,null),e.bindBufferBase(e.UNIFORM_BUFFER,n,r),r}function d(){for(let e=0;e<s;e++)if(o.indexOf(e)===-1)return o.push(e),e;return R(`WebGLRenderer: Maximum number of simultaneously usable uniforms groups reached.`),0}function f(t){let n=i[t.id],r=t.uniforms,a=t.__cache;e.bindBuffer(e.UNIFORM_BUFFER,n);for(let e=0,t=r.length;e<t;e++){let t=r[e];if(Array.isArray(t))for(let n=0,r=t.length;n<r;n++)p(t[n],e,n,a);else p(t,e,0,a)}e.bindBuffer(e.UNIFORM_BUFFER,null)}function p(t,n,r,i){if(h(t,n,r,i)===!0){let n=t.__offset,r=t.value;if(Array.isArray(r)){let e=0;for(let n=0;n<r.length;n++){let i=r[n],a=_(i);m(i,t.__data,e),typeof i!=`number`&&typeof i!=`boolean`&&!i.isMatrix3&&!ArrayBuffer.isView(i)&&(e+=a.storage/Float32Array.BYTES_PER_ELEMENT)}}else m(r,t.__data,0);e.bufferSubData(e.UNIFORM_BUFFER,n,t.__data)}}function m(e,t,n){typeof e==`number`||typeof e==`boolean`?t[0]=e:e.isMatrix3?(t[0]=e.elements[0],t[1]=e.elements[1],t[2]=e.elements[2],t[3]=0,t[4]=e.elements[3],t[5]=e.elements[4],t[6]=e.elements[5],t[7]=0,t[8]=e.elements[6],t[9]=e.elements[7],t[10]=e.elements[8],t[11]=0):ArrayBuffer.isView(e)?t.set(new e.constructor(e.buffer,e.byteOffset,t.length)):e.toArray(t,n)}function h(e,t,n,r){let i=e.value,a=t+`_`+n;if(r[a]===void 0)return typeof i==`number`||typeof i==`boolean`?r[a]=i:ArrayBuffer.isView(i)?r[a]=i.slice():r[a]=i.clone(),!0;{let e=r[a];if(typeof i==`number`||typeof i==`boolean`){if(e!==i)return r[a]=i,!0}else if(ArrayBuffer.isView(i))return!0;else if(e.equals(i)===!1)return e.copy(i),!0}return!1}function g(e){let t=e.uniforms,n=0;for(let e=0,r=t.length;e<r;e++){let r=Array.isArray(t[e])?t[e]:[t[e]];for(let e=0,t=r.length;e<t;e++){let t=r[e],i=Array.isArray(t.value)?t.value:[t.value];for(let e=0,r=i.length;e<r;e++){let r=i[e],a=_(r),o=n%16,s=o%a.boundary,c=o+s;n+=s,c!==0&&16-c<a.storage&&(n+=16-c),t.__data=new Float32Array(a.storage/Float32Array.BYTES_PER_ELEMENT),t.__offset=n,n+=a.storage}}}let r=n%16;return r>0&&(n+=16-r),e.__size=n,e.__cache={},this}function _(e){let t={boundary:0,storage:0};return typeof e==`number`||typeof e==`boolean`?(t.boundary=4,t.storage=4):e.isVector2?(t.boundary=8,t.storage=8):e.isVector3||e.isColor?(t.boundary=16,t.storage=12):e.isVector4?(t.boundary=16,t.storage=16):e.isMatrix3?(t.boundary=48,t.storage=48):e.isMatrix4?(t.boundary=64,t.storage=64):e.isTexture?L(`WebGLRenderer: Texture samplers can not be part of an uniforms group.`):ArrayBuffer.isView(e)?(t.boundary=16,t.storage=e.byteLength):L(`WebGLRenderer: Unsupported uniform value type.`,e),t}function v(t){let n=t.target;n.removeEventListener(`dispose`,v);let r=o.indexOf(n.__bindingPointIndex);o.splice(r,1),e.deleteBuffer(i[n.id]),delete i[n.id],delete a[n.id]}function y(){for(let t in i)e.deleteBuffer(i[t]);o=[],i={},a={}}return{bind:c,update:l,dispose:y}}var zl=new Uint16Array([12469,15057,12620,14925,13266,14620,13807,14376,14323,13990,14545,13625,14713,13328,14840,12882,14931,12528,14996,12233,15039,11829,15066,11525,15080,11295,15085,10976,15082,10705,15073,10495,13880,14564,13898,14542,13977,14430,14158,14124,14393,13732,14556,13410,14702,12996,14814,12596,14891,12291,14937,11834,14957,11489,14958,11194,14943,10803,14921,10506,14893,10278,14858,9960,14484,14039,14487,14025,14499,13941,14524,13740,14574,13468,14654,13106,14743,12678,14818,12344,14867,11893,14889,11509,14893,11180,14881,10751,14852,10428,14812,10128,14765,9754,14712,9466,14764,13480,14764,13475,14766,13440,14766,13347,14769,13070,14786,12713,14816,12387,14844,11957,14860,11549,14868,11215,14855,10751,14825,10403,14782,10044,14729,9651,14666,9352,14599,9029,14967,12835,14966,12831,14963,12804,14954,12723,14936,12564,14917,12347,14900,11958,14886,11569,14878,11247,14859,10765,14828,10401,14784,10011,14727,9600,14660,9289,14586,8893,14508,8533,15111,12234,15110,12234,15104,12216,15092,12156,15067,12010,15028,11776,14981,11500,14942,11205,14902,10752,14861,10393,14812,9991,14752,9570,14682,9252,14603,8808,14519,8445,14431,8145,15209,11449,15208,11451,15202,11451,15190,11438,15163,11384,15117,11274,15055,10979,14994,10648,14932,10343,14871,9936,14803,9532,14729,9218,14645,8742,14556,8381,14461,8020,14365,7603,15273,10603,15272,10607,15267,10619,15256,10631,15231,10614,15182,10535,15118,10389,15042,10167,14963,9787,14883,9447,14800,9115,14710,8665,14615,8318,14514,7911,14411,7507,14279,7198,15314,9675,15313,9683,15309,9712,15298,9759,15277,9797,15229,9773,15166,9668,15084,9487,14995,9274,14898,8910,14800,8539,14697,8234,14590,7790,14479,7409,14367,7067,14178,6621,15337,8619,15337,8631,15333,8677,15325,8769,15305,8871,15264,8940,15202,8909,15119,8775,15022,8565,14916,8328,14804,8009,14688,7614,14569,7287,14448,6888,14321,6483,14088,6171,15350,7402,15350,7419,15347,7480,15340,7613,15322,7804,15287,7973,15229,8057,15148,8012,15046,7846,14933,7611,14810,7357,14682,7069,14552,6656,14421,6316,14251,5948,14007,5528,15356,5942,15356,5977,15353,6119,15348,6294,15332,6551,15302,6824,15249,7044,15171,7122,15070,7050,14949,6861,14818,6611,14679,6349,14538,6067,14398,5651,14189,5311,13935,4958,15359,4123,15359,4153,15356,4296,15353,4646,15338,5160,15311,5508,15263,5829,15188,6042,15088,6094,14966,6001,14826,5796,14678,5543,14527,5287,14377,4985,14133,4586,13869,4257,15360,1563,15360,1642,15358,2076,15354,2636,15341,3350,15317,4019,15273,4429,15203,4732,15105,4911,14981,4932,14836,4818,14679,4621,14517,4386,14359,4156,14083,3795,13808,3437,15360,122,15360,137,15358,285,15355,636,15344,1274,15322,2177,15281,2765,15215,3223,15120,3451,14995,3569,14846,3567,14681,3466,14511,3305,14344,3121,14037,2800,13753,2467,15360,0,15360,1,15359,21,15355,89,15346,253,15325,479,15287,796,15225,1148,15133,1492,15008,1749,14856,1882,14685,1886,14506,1783,14324,1608,13996,1398,13702,1183]),Bl=null;function Vl(){return Bl===null&&(Bl=new Yr(zl,16,16,M,x),Bl.name=`DFG_LUT`,Bl.minFilter=d,Bl.magFilter=d,Bl.wrapS=o,Bl.wrapT=o,Bl.generateMipmaps=!1,Bl.needsUpdate=!0),Bl}var Hl=class{constructor(e={}){let{canvas:t=et(),context:n=null,depth:r=!0,stencil:i=!1,alpha:a=!1,antialias:o=!1,premultipliedAlpha:s=!0,preserveDrawingBuffer:c=!1,powerPreference:l=`default`,failIfMajorPerformanceCaveat:u=!1,reversedDepthBuffer:d=!1,outputBufferType:f=m}=e;this.isWebGLRenderer=!0;let h;if(n!==null){if(typeof WebGLRenderingContext<`u`&&n instanceof WebGLRenderingContext)throw Error(`THREE.WebGLRenderer: WebGL 1 is not supported since r163.`);h=n.getContextAttributes().alpha}else h=a;let g=f,v=new Set([re,ne,j]),b=new Set([m,y,_,w,S,C]),T=new Uint32Array(4),E=new Int32Array(4),D=new V,O=null,k=null,A=[],ee=[],te=null;this.domElement=t,this.debug={checkShaderErrors:!0,onShaderError:null},this.autoClear=!0,this.autoClearColor=!0,this.autoClearDepth=!0,this.autoClearStencil=!0,this.sortObjects=!0,this.clippingPlanes=[],this.localClippingEnabled=!1,this.toneMapping=0,this.toneMappingExposure=1,this.transmissionResolutionScale=1;let M=this,ie=!1,ae=null,oe=null,se=null,ce=null;this._outputColorSpace=We;let le=0,ue=0,N=null,de=-1,fe=null,pe=new Ft,me=new Ft,he=null,ge=new W(0),_e=0,ve=t.width,ye=t.height,be=1,xe=null,Se=null,Ce=new Ft(0,0,ve,ye),we=new Ft(0,0,ve,ye),Te=!1,Ee=new ri,De=!1,Oe=!1,ke=new U,Ae=new V,je=new Ft,Me={background:null,fog:null,environment:null,overrideMaterial:null,isScene:!0},Ne=!1;function Pe(){return N===null?be:1}let P=n;function Fe(e,n){return t.getContext(e,n)}try{let e={alpha:!0,depth:r,stencil:i,antialias:o,premultipliedAlpha:s,preserveDrawingBuffer:c,powerPreference:l,failIfMajorPerformanceCaveat:u};if(`setAttribute`in t&&t.setAttribute(`data-engine`,`three.js r185`),t.addEventListener(`webglcontextlost`,ut,!1),t.addEventListener(`webglcontextrestored`,dt,!1),t.addEventListener(`webglcontextcreationerror`,ft,!1),P===null){let t=`webgl2`;if(P=Fe(t,e),P===null)throw Fe(t)?Error(`THREE.WebGLRenderer: Error creating WebGL context with your selected attributes.`):Error(`THREE.WebGLRenderer: Error creating WebGL context.`)}}catch(e){throw R(`WebGLRenderer: `+e.message),e}let Ie,Le,F,Re,I,ze,Be,Ve,He,Ue,Ge,Ke,qe,Je,Ye,Ze,Qe,$e,tt,nt,it,at,st;function ct(){Ie=new os(P),Ie.init(),it=new Al(P,Ie),Le=new Io(P,Ie,e,it),F=new Ol(P,Ie),Le.reversedDepthBuffer&&d&&F.buffers.depth.setReversed(!0),oe=P.createFramebuffer(),se=P.createFramebuffer(),ce=P.createFramebuffer(),Re=new ls(P),I=new cl,ze=new kl(P,Ie,F,I,Le,it,Re),Be=new as(M),Ve=new Oo(P),at=new Po(P,Ve),He=new ss(P,Ve,Re,at),Ue=new ds(P,He,Ve,at,Re),$e=new us(P,Le,ze),Ye=new Lo(I),Ge=new sl(M,Be,Ie,Le,at,Ye),Ke=new Ll(M,I),qe=new fl,Je=new yl(Ie),Qe=new No(M,Be,F,Ue,h,s),Ze=new Dl(M,Ue,Le),st=new Rl(P,Re,Le,F),tt=new Fo(P,Ie,Re),nt=new cs(P,Ie,Re),Re.programs=Ge.programs,M.capabilities=Le,M.extensions=Ie,M.properties=I,M.renderLists=qe,M.shadowMap=Ze,M.state=F,M.info=Re}ct(),g!==1009&&(te=new ps(g,t.width,t.height,o,r,i));let lt=new Pl(M,P);this.xr=lt,this.getContext=function(){return P},this.getContextAttributes=function(){return P.getContextAttributes()},this.forceContextLoss=function(){let e=Ie.get(`WEBGL_lose_context`);e&&e.loseContext()},this.forceContextRestore=function(){let e=Ie.get(`WEBGL_lose_context`);e&&e.restoreContext()},this.getPixelRatio=function(){return be},this.setPixelRatio=function(e){e!==void 0&&(be=e,this.setSize(ve,ye,!1))},this.getSize=function(e){return e.set(ve,ye)},this.setSize=function(e,n,r=!0){if(lt.isPresenting){L(`WebGLRenderer: Can't change size while VR device is presenting.`);return}ve=e,ye=n,t.width=Math.floor(e*be),t.height=Math.floor(n*be),r===!0&&(t.style.width=e+`px`,t.style.height=n+`px`),te!==null&&te.setSize(t.width,t.height),this.setViewport(0,0,e,n)},this.getDrawingBufferSize=function(e){return e.set(ve*be,ye*be).floor()},this.setDrawingBufferSize=function(e,n,r){ve=e,ye=n,be=r,t.width=Math.floor(e*r),t.height=Math.floor(n*r),this.setViewport(0,0,e,n)},this.setEffects=function(e){if(g===1009){R(`WebGLRenderer: setEffects() requires outputBufferType set to HalfFloatType or FloatType.`);return}if(e){for(let t=0;t<e.length;t++)if(e[t].isOutputPass===!0){L(`WebGLRenderer: OutputPass is not needed in setEffects(). Tone mapping and color space conversion are applied automatically.`);break}}te.setEffects(e||[])},this.getCurrentViewport=function(e){return e.copy(pe)},this.getViewport=function(e){return e.copy(Ce)},this.setViewport=function(e,t,n,r){e.isVector4?Ce.set(e.x,e.y,e.z,e.w):Ce.set(e,t,n,r),F.viewport(pe.copy(Ce).multiplyScalar(be).round())},this.getScissor=function(e){return e.copy(we)},this.setScissor=function(e,t,n,r){e.isVector4?we.set(e.x,e.y,e.z,e.w):we.set(e,t,n,r),F.scissor(me.copy(we).multiplyScalar(be).round())},this.getScissorTest=function(){return Te},this.setScissorTest=function(e){F.setScissorTest(Te=e)},this.setOpaqueSort=function(e){xe=e},this.setTransparentSort=function(e){Se=e},this.getClearColor=function(e){return e.copy(Qe.getClearColor())},this.setClearColor=function(){Qe.setClearColor(...arguments)},this.getClearAlpha=function(){return Qe.getClearAlpha()},this.setClearAlpha=function(){Qe.setClearAlpha(...arguments)},this.clear=function(e=!0,t=!0,n=!0){let r=0;if(e){let e=!1;if(N!==null){let t=N.texture.format;e=v.has(t)}if(e){let e=N.texture.type,t=b.has(e),n=Qe.getClearColor(),r=Qe.getClearAlpha(),i=n.r,a=n.g,o=n.b;t?(T[0]=i,T[1]=a,T[2]=o,T[3]=r,P.clearBufferuiv(P.COLOR,0,T)):(E[0]=i,E[1]=a,E[2]=o,E[3]=r,P.clearBufferiv(P.COLOR,0,E))}else r|=P.COLOR_BUFFER_BIT}t&&(r|=P.DEPTH_BUFFER_BIT,this.state.buffers.depth.setMask(!0)),n&&(r|=P.STENCIL_BUFFER_BIT,this.state.buffers.stencil.setMask(4294967295)),r!==0&&P.clear(r)},this.clearColor=function(){this.clear(!0,!1,!1)},this.clearDepth=function(){this.clear(!1,!0,!1)},this.clearStencil=function(){this.clear(!1,!1,!0)},this.setNodesHandler=function(e){e.setRenderer(this),ae=e},this.dispose=function(){t.removeEventListener(`webglcontextlost`,ut,!1),t.removeEventListener(`webglcontextrestored`,dt,!1),t.removeEventListener(`webglcontextcreationerror`,ft,!1),Qe.dispose(),qe.dispose(),Je.dispose(),I.dispose(),Be.dispose(),Ue.dispose(),at.dispose(),st.dispose(),Ge.dispose(),lt.dispose(),lt.removeEventListener(`sessionstart`,_t),lt.removeEventListener(`sessionend`,vt),yt.stop()};function ut(e){e.preventDefault(),rt(`WebGLRenderer: Context Lost.`),ie=!0}function dt(){rt(`WebGLRenderer: Context Restored.`),ie=!1;let e=Re.autoReset,t=Ze.enabled,n=Ze.autoUpdate,r=Ze.needsUpdate,i=Ze.type;ct(),Re.autoReset=e,Ze.enabled=t,Ze.autoUpdate=n,Ze.needsUpdate=r,Ze.type=i}function ft(e){R(`WebGLRenderer: A WebGL context could not be created. Reason: `,e.statusMessage)}function z(e){let t=e.target;t.removeEventListener(`dispose`,z),pt(t)}function pt(e){mt(e),I.remove(e)}function mt(e){let t=I.get(e).programs;t!==void 0&&(t.forEach(function(e){Ge.releaseProgram(e)}),e.isShaderMaterial&&Ge.releaseShaderCache(e))}this.renderBufferDirect=function(e,t,n,r,i,a){t===null&&(t=Me);let o=i.isMesh&&i.matrixWorld.determinantAffine()<0,s=kt(e,t,n,r,i);F.setMaterial(r,o);let c=n.index,l=1;if(r.wireframe===!0){if(c=He.getWireframeAttribute(n),c===void 0)return;l=2}let u=n.drawRange,d=n.attributes.position,f=u.start*l,p=(u.start+u.count)*l;a!==null&&(f=Math.max(f,a.start*l),p=Math.min(p,(a.start+a.count)*l)),c===null?d!=null&&(f=Math.max(f,0),p=Math.min(p,d.count)):(f=Math.max(f,0),p=Math.min(p,c.count));let m=p-f;if(m<0||m===1/0)return;at.setup(i,r,s,n,c);let h,g=tt;if(c!==null&&(h=Ve.get(c),g=nt,g.setIndex(h)),i.isMesh)r.wireframe===!0?(F.setLineWidth(r.wireframeLinewidth*Pe()),g.setMode(P.LINES)):g.setMode(P.TRIANGLES);else if(i.isLine){let e=r.linewidth;e===void 0&&(e=1),F.setLineWidth(e*Pe()),i.isLineSegments?g.setMode(P.LINES):i.isLineLoop?g.setMode(P.LINE_LOOP):g.setMode(P.LINE_STRIP)}else i.isPoints?g.setMode(P.POINTS):i.isSprite&&g.setMode(P.TRIANGLES);if(i.isBatchedMesh)if(Ie.get(`WEBGL_multi_draw`))g.renderMultiDraw(i._multiDrawStarts,i._multiDrawCounts,i._multiDrawCount);else{let e=i._multiDrawStarts,t=i._multiDrawCounts,n=i._multiDrawCount,a=c?Ve.get(c).bytesPerElement:1,o=I.get(r).currentProgram.getUniforms();for(let r=0;r<n;r++)o.setValue(P,`_gl_DrawID`,r),g.render(e[r]/a,t[r])}else if(i.isInstancedMesh)g.renderInstances(f,m,i.count);else if(n.isInstancedBufferGeometry){let e=n._maxInstanceCount===void 0?1/0:n._maxInstanceCount,t=Math.min(n.instanceCount,e);g.renderInstances(f,m,t)}else g.render(f,m)};function ht(e,t,n){e.transparent===!0&&e.side===2&&e.forceSinglePass===!1?(e.side=1,e.needsUpdate=!0,Tt(e,t,n),e.side=0,e.needsUpdate=!0,Tt(e,t,n),e.side=2):Tt(e,t,n)}this.compile=function(e,t,n=null){n===null&&(n=e),k=Je.get(n),k.init(t),ee.push(k),n.traverseVisible(function(e){e.isLight&&e.layers.test(t.layers)&&(k.pushLight(e),e.castShadow&&k.pushShadow(e))}),e!==n&&e.traverseVisible(function(e){e.isLight&&e.layers.test(t.layers)&&(k.pushLight(e),e.castShadow&&k.pushShadow(e))}),k.setupLights();let r=new Set;return e.traverse(function(e){if(!(e.isMesh||e.isPoints||e.isLine||e.isSprite))return;let t=e.material;if(t)if(Array.isArray(t))for(let i=0;i<t.length;i++){let a=t[i];ht(a,n,e),r.add(a)}else ht(t,n,e),r.add(t)}),k=ee.pop(),r},this.compileAsync=function(e,t,n=null){let r=this.compile(e,t,n);return new Promise(t=>{function n(){if(r.forEach(function(e){I.get(e).currentProgram.isReady()&&r.delete(e)}),r.size===0){t(e);return}setTimeout(n,10)}Ie.get(`KHR_parallel_shader_compile`)===null?setTimeout(n,10):n()})};let gt=null;function B(e){gt&&gt(e)}function _t(){yt.stop()}function vt(){yt.start()}let yt=new Do;yt.setAnimationLoop(B),typeof self<`u`&&yt.setContext(self),this.setAnimationLoop=function(e){gt=e,lt.setAnimationLoop(e),e===null?yt.stop():yt.start()},lt.addEventListener(`sessionstart`,_t),lt.addEventListener(`sessionend`,vt),this.render=function(e,t){if(t!==void 0&&t.isCamera!==!0){R(`WebGLRenderer.render: camera is not an instance of THREE.Camera.`);return}if(ie===!0)return;ae!==null&&ae.renderStart(e,t);let n=lt.enabled===!0&&lt.isPresenting===!0,r=te!==null&&(N===null||n)&&te.begin(M,N);if(e.matrixWorldAutoUpdate===!0&&e.updateMatrixWorld(),t.parent===null&&t.matrixWorldAutoUpdate===!0&&t.updateMatrixWorld(),lt.enabled===!0&&lt.isPresenting===!0&&(te===null||te.isCompositing()===!1)&&(lt.cameraAutoUpdate===!0&&lt.updateCamera(t),t=lt.getCamera()),e.isScene===!0&&e.onBeforeRender(M,e,t,N),k=Je.get(e,ee.length),k.init(t),k.state.textureUnits=ze.getTextureUnits(),ee.push(k),ke.multiplyMatrices(t.projectionMatrix,t.matrixWorldInverse),Ee.setFromProjectionMatrix(ke,Xe,t.reversedDepth),Oe=this.localClippingEnabled,De=Ye.init(this.clippingPlanes,Oe),O=qe.get(e,A.length),O.init(),A.push(O),lt.enabled===!0&&lt.isPresenting===!0){let e=M.xr.getDepthSensingMesh();e!==null&&H(e,t,-1/0,M.sortObjects)}H(e,t,0,M.sortObjects),O.finish(),M.sortObjects===!0&&O.sort(xe,Se,t.reversedDepth),Ne=lt.enabled===!1||lt.isPresenting===!1||lt.hasDepthSensing()===!1,Ne&&Qe.addToRenderList(O,e),this.info.render.frame++,this.info.autoReset===!0&&this.info.reset(),De===!0&&Ye.beginShadows();let i=k.state.shadowsArray;if(Ze.render(i,e,t),De===!0&&Ye.endShadows(),(r&&te.hasRenderPass())===!1){let n=O.opaque,r=O.transmissive;if(k.setupLights(),t.isArrayCamera){let i=t.cameras;if(r.length>0)for(let t=0,a=i.length;t<a;t++){let a=i[t];xt(n,r,e,a)}Ne&&Qe.render(e);for(let t=0,n=i.length;t<n;t++){let n=i[t];bt(O,e,n,n.viewport)}}else r.length>0&&xt(n,r,e,t),Ne&&Qe.render(e),bt(O,e,t)}N!==null&&ue===0&&(ze.updateMultisampleRenderTarget(N),ze.updateRenderTargetMipmap(N)),r&&te.end(M),e.isScene===!0&&e.onAfterRender(M,e,t),at.resetDefaultState(),de=-1,fe=null,ee.pop(),ee.length>0?(k=ee[ee.length-1],ze.setTextureUnits(k.state.textureUnits),De===!0&&Ye.setGlobalState(M.clippingPlanes,k.state.camera)):k=null,A.pop(),O=A.length>0?A[A.length-1]:null,ae!==null&&ae.renderEnd()};function H(e,t,n,r){if(e.visible===!1)return;if(e.layers.test(t.layers)){if(e.isGroup)n=e.renderOrder;else if(e.isLOD)e.autoUpdate===!0&&e.update(t);else if(e.isLightProbeGrid)k.pushLightProbeGrid(e);else if(e.isLight)k.pushLight(e),e.castShadow&&k.pushShadow(e);else if(e.isSprite){if(!e.frustumCulled||Ee.intersectsSprite(e)){r&&je.setFromMatrixPosition(e.matrixWorld).applyMatrix4(ke);let t=Ue.update(e),i=e.material;i.visible&&O.push(e,t,i,n,je.z,null)}}else if((e.isMesh||e.isLine||e.isPoints)&&(!e.frustumCulled||Ee.intersectsObject(e))){let t=Ue.update(e),i=e.material;if(r&&(e.boundingSphere===void 0?(t.boundingSphere===null&&t.computeBoundingSphere(),je.copy(t.boundingSphere.center)):(e.boundingSphere===null&&e.computeBoundingSphere(),je.copy(e.boundingSphere.center)),je.applyMatrix4(e.matrixWorld).applyMatrix4(ke)),Array.isArray(i)){let r=t.groups;for(let a=0,o=r.length;a<o;a++){let o=r[a],s=i[o.materialIndex];s&&s.visible&&O.push(e,t,s,n,je.z,o)}}else i.visible&&O.push(e,t,i,n,je.z,null)}}let i=e.children;for(let e=0,a=i.length;e<a;e++)H(i[e],t,n,r)}function bt(e,t,n,r){let{opaque:i,transmissive:a,transparent:o}=e;k.setupLightsView(n),De===!0&&Ye.setGlobalState(M.clippingPlanes,n),r&&F.viewport(pe.copy(r)),i.length>0&&St(i,t,n),a.length>0&&St(a,t,n),o.length>0&&St(o,t,n),F.buffers.depth.setTest(!0),F.buffers.depth.setMask(!0),F.buffers.color.setMask(!0),F.setPolygonOffset(!1)}function xt(e,t,n,r){if((n.isScene===!0?n.overrideMaterial:null)!==null)return;if(k.state.transmissionRenderTarget[r.id]===void 0){let e=Ie.has(`EXT_color_buffer_half_float`)||Ie.has(`EXT_color_buffer_float`);k.state.transmissionRenderTarget[r.id]=new Lt(1,1,{generateMipmaps:!0,type:e?x:m,minFilter:p,samples:Math.max(4,Le.samples),stencilBuffer:i,resolveDepthBuffer:!1,resolveStencilBuffer:!1,colorSpace:wt.workingColorSpace})}let a=k.state.transmissionRenderTarget[r.id],o=r.viewport||pe;a.setSize(o.z*M.transmissionResolutionScale,o.w*M.transmissionResolutionScale);let s=M.getRenderTarget(),c=M.getActiveCubeFace(),l=M.getActiveMipmapLevel();M.setRenderTarget(a),M.getClearColor(ge),_e=M.getClearAlpha(),_e<1&&M.setClearColor(16777215,.5),M.clear(),Ne&&Qe.render(n);let u=M.toneMapping;M.toneMapping=0;let d=r.viewport;if(r.viewport!==void 0&&(r.viewport=void 0),k.setupLightsView(r),De===!0&&Ye.setGlobalState(M.clippingPlanes,r),St(e,n,r),ze.updateMultisampleRenderTarget(a),ze.updateRenderTargetMipmap(a),Ie.has(`WEBGL_multisampled_render_to_texture`)===!1){let e=!1;for(let i=0,a=t.length;i<a;i++){let{object:a,geometry:o,material:s,group:c}=t[i];if(s.side===2&&a.layers.test(r.layers)){let t=s.side;s.side=1,s.needsUpdate=!0,Ct(a,n,r,o,s,c),s.side=t,s.needsUpdate=!0,e=!0}}e===!0&&(ze.updateMultisampleRenderTarget(a),ze.updateRenderTargetMipmap(a))}M.setRenderTarget(s,c,l),M.setClearColor(ge,_e),d!==void 0&&(r.viewport=d),M.toneMapping=u}function St(e,t,n){let r=t.isScene===!0?t.overrideMaterial:null;for(let i=0,a=e.length;i<a;i++){let a=e[i],{object:o,geometry:s,group:c}=a,l=a.material;l.allowOverride===!0&&r!==null&&(l=r),o.layers.test(n.layers)&&Ct(o,t,n,s,l,c)}}function Ct(e,t,n,r,i,a){e.onBeforeRender(M,t,n,r,i,a),e.modelViewMatrix.multiplyMatrices(n.matrixWorldInverse,e.matrixWorld),e.normalMatrix.getNormalMatrix(e.modelViewMatrix),i.onBeforeRender(M,t,n,r,e,a),i.transparent===!0&&i.side===2&&i.forceSinglePass===!1?(i.side=1,i.needsUpdate=!0,M.renderBufferDirect(n,t,r,i,e,a),i.side=0,i.needsUpdate=!0,M.renderBufferDirect(n,t,r,i,e,a),i.side=2):M.renderBufferDirect(n,t,r,i,e,a),e.onAfterRender(M,t,n,r,i,a)}function Tt(e,t,n){t.isScene!==!0&&(t=Me);let r=I.get(e),i=k.state.lights,a=k.state.shadowsArray,o=i.state.version,s=Ge.getParameters(e,i.state,a,t,n,k.state.lightProbeGridArray),c=Ge.getProgramCacheKey(s),l=r.programs;r.environment=e.isMeshStandardMaterial||e.isMeshLambertMaterial||e.isMeshPhongMaterial?t.environment:null,r.fog=t.fog;let u=e.isMeshStandardMaterial||e.isMeshLambertMaterial&&!e.envMap||e.isMeshPhongMaterial&&!e.envMap;r.envMap=Be.get(e.envMap||r.environment,u),r.envMapRotation=r.environment!==null&&e.envMap===null?t.environmentRotation:e.envMapRotation,l===void 0&&(e.addEventListener(`dispose`,z),l=new Map,r.programs=l);let d=l.get(c);if(d!==void 0){if(r.currentProgram===d&&r.lightsStateVersion===o)return Dt(e,s),d}else s.uniforms=Ge.getUniforms(e),ae!==null&&e.isNodeMaterial&&ae.build(e,n,s),e.onBeforeCompile(s,M),d=Ge.acquireProgram(s,c),l.set(c,d),r.uniforms=s.uniforms;let f=r.uniforms;return(!e.isShaderMaterial&&!e.isRawShaderMaterial||e.clipping===!0)&&(f.clippingPlanes=Ye.uniform),Dt(e,s),r.needsLights=jt(e),r.lightsStateVersion=o,r.needsLights&&(f.ambientLightColor.value=i.state.ambient,f.lightProbe.value=i.state.probe,f.directionalLights.value=i.state.directional,f.directionalLightShadows.value=i.state.directionalShadow,f.spotLights.value=i.state.spot,f.spotLightShadows.value=i.state.spotShadow,f.rectAreaLights.value=i.state.rectArea,f.ltc_1.value=i.state.rectAreaLTC1,f.ltc_2.value=i.state.rectAreaLTC2,f.pointLights.value=i.state.point,f.pointLightShadows.value=i.state.pointShadow,f.hemisphereLights.value=i.state.hemi,f.directionalShadowMatrix.value=i.state.directionalShadowMatrix,f.spotLightMatrix.value=i.state.spotLightMatrix,f.spotLightMap.value=i.state.spotLightMap,f.pointShadowMatrix.value=i.state.pointShadowMatrix),r.lightProbeGrid=k.state.lightProbeGridArray.length>0,r.currentProgram=d,r.uniformsList=null,d}function Et(e){if(e.uniformsList===null){let t=e.currentProgram.getUniforms();e.uniformsList=bc.seqWithValue(t.seq,e.uniforms)}return e.uniformsList}function Dt(e,t){let n=I.get(e);n.outputColorSpace=t.outputColorSpace,n.batching=t.batching,n.batchingColor=t.batchingColor,n.instancing=t.instancing,n.instancingColor=t.instancingColor,n.instancingMorph=t.instancingMorph,n.skinning=t.skinning,n.morphTargets=t.morphTargets,n.morphNormals=t.morphNormals,n.morphColors=t.morphColors,n.morphTargetsCount=t.morphTargetsCount,n.numClippingPlanes=t.numClippingPlanes,n.numIntersection=t.numClipIntersection,n.vertexAlphas=t.vertexAlphas,n.vertexTangents=t.vertexTangents,n.toneMapping=t.toneMapping}function Ot(e,t){if(e.length===0)return null;if(e.length===1)return e[0].texture===null?null:e[0];D.setFromMatrixPosition(t.matrixWorld);for(let t=0,n=e.length;t<n;t++){let n=e[t];if(n.texture!==null&&n.boundingBox.containsPoint(D))return n}return null}function kt(e,t,n,r,i){t.isScene!==!0&&(t=Me),ze.resetTextureUnits();let a=t.fog,o=r.isMeshStandardMaterial||r.isMeshLambertMaterial||r.isMeshPhongMaterial?t.environment:null,s=N===null?M.outputColorSpace:N.isXRRenderTarget===!0?N.texture.colorSpace:wt.workingColorSpace,c=r.isMeshStandardMaterial||r.isMeshLambertMaterial&&!r.envMap||r.isMeshPhongMaterial&&!r.envMap,l=Be.get(r.envMap||o,c),u=r.vertexColors===!0&&!!n.attributes.color&&n.attributes.color.itemSize===4,d=!!n.attributes.tangent&&(!!r.normalMap||r.anisotropy>0),f=!!n.morphAttributes.position,p=!!n.morphAttributes.normal,m=!!n.morphAttributes.color,h=0;r.toneMapped&&(N===null||N.isXRRenderTarget===!0)&&(h=M.toneMapping);let g=n.morphAttributes.position||n.morphAttributes.normal||n.morphAttributes.color,_=g===void 0?0:g.length,v=I.get(r),y=k.state.lights;if(De===!0&&(Oe===!0||e!==fe)){let t=e===fe&&r.id===de;Ye.setState(r,e,t)}let b=!1;r.version===v.__version?v.needsLights&&v.lightsStateVersion!==y.state.version?b=!0:v.outputColorSpace===s?i.isBatchedMesh&&v.batching===!1||!i.isBatchedMesh&&v.batching===!0||i.isBatchedMesh&&v.batchingColor===!0&&i.colorTexture===null||i.isBatchedMesh&&v.batchingColor===!1&&i.colorTexture!==null||i.isInstancedMesh&&v.instancing===!1||!i.isInstancedMesh&&v.instancing===!0||i.isSkinnedMesh&&v.skinning===!1||!i.isSkinnedMesh&&v.skinning===!0||i.isInstancedMesh&&v.instancingColor===!0&&i.instanceColor===null||i.isInstancedMesh&&v.instancingColor===!1&&i.instanceColor!==null||i.isInstancedMesh&&v.instancingMorph===!0&&i.morphTexture===null||i.isInstancedMesh&&v.instancingMorph===!1&&i.morphTexture!==null?b=!0:v.envMap===l?r.fog===!0&&v.fog!==a||v.numClippingPlanes!==void 0&&(v.numClippingPlanes!==Ye.numPlanes||v.numIntersection!==Ye.numIntersection)?b=!0:v.vertexAlphas===u&&v.vertexTangents===d&&v.morphTargets===f&&v.morphNormals===p&&v.morphColors===m&&v.toneMapping===h&&v.morphTargetsCount===_?!!v.lightProbeGrid!=k.state.lightProbeGridArray.length>0&&(b=!0):b=!0:b=!0:b=!0:(b=!0,v.__version=r.version);let x=v.currentProgram;b===!0&&(x=Tt(r,t,i),ae&&r.isNodeMaterial&&ae.onUpdateProgram(r,x,v));let S=!1,C=!1,w=!1,T=x.getUniforms(),E=v.uniforms;if(F.useProgram(x.program)&&(S=!0,C=!0,w=!0),r.id!==de&&(de=r.id,C=!0),v.needsLights){let e=Ot(k.state.lightProbeGridArray,i);v.lightProbeGrid!==e&&(v.lightProbeGrid=e,C=!0)}if(S||fe!==e){F.buffers.depth.getReversed()&&e.reversedDepth!==!0&&(e._reversedDepth=!0,e.updateProjectionMatrix()),T.setValue(P,`projectionMatrix`,e.projectionMatrix),T.setValue(P,`viewMatrix`,e.matrixWorldInverse);let t=T.map.cameraPosition;t!==void 0&&t.setValue(P,Ae.setFromMatrixPosition(e.matrixWorld)),Le.logarithmicDepthBuffer&&T.setValue(P,`logDepthBufFC`,2/(Math.log(e.far+1)/Math.LN2)),(r.isMeshPhongMaterial||r.isMeshToonMaterial||r.isMeshLambertMaterial||r.isMeshBasicMaterial||r.isMeshStandardMaterial||r.isShaderMaterial)&&T.setValue(P,`isOrthographic`,e.isOrthographicCamera===!0),fe!==e&&(fe=e,C=!0,w=!0)}if(v.needsLights&&(y.state.directionalShadowMap.length>0&&T.setValue(P,`directionalShadowMap`,y.state.directionalShadowMap,ze),y.state.spotShadowMap.length>0&&T.setValue(P,`spotShadowMap`,y.state.spotShadowMap,ze),y.state.pointShadowMap.length>0&&T.setValue(P,`pointShadowMap`,y.state.pointShadowMap,ze)),i.isSkinnedMesh){T.setOptional(P,i,`bindMatrix`),T.setOptional(P,i,`bindMatrixInverse`);let e=i.skeleton;e&&(e.boneTexture===null&&e.computeBoneTexture(),T.setValue(P,`boneTexture`,e.boneTexture,ze))}i.isBatchedMesh&&(T.setOptional(P,i,`batchingTexture`),T.setValue(P,`batchingTexture`,i._matricesTexture,ze),T.setOptional(P,i,`batchingIdTexture`),T.setValue(P,`batchingIdTexture`,i._indirectTexture,ze),T.setOptional(P,i,`batchingColorTexture`),i._colorsTexture!==null&&T.setValue(P,`batchingColorTexture`,i._colorsTexture,ze));let D=n.morphAttributes;if((D.position!==void 0||D.normal!==void 0||D.color!==void 0)&&$e.update(i,n,x),(C||v.receiveShadow!==i.receiveShadow)&&(v.receiveShadow=i.receiveShadow,T.setValue(P,`receiveShadow`,i.receiveShadow)),(r.isMeshStandardMaterial||r.isMeshLambertMaterial||r.isMeshPhongMaterial)&&r.envMap===null&&t.environment!==null&&(E.envMapIntensity.value=t.environmentIntensity),E.dfgLUT!==void 0&&(E.dfgLUT.value=Vl()),C){if(T.setValue(P,`toneMappingExposure`,M.toneMappingExposure),v.needsLights&&At(E,w),a&&r.fog===!0&&Ke.refreshFogUniforms(E,a),Ke.refreshMaterialUniforms(E,r,be,ye,k.state.transmissionRenderTarget[e.id]),v.needsLights&&v.lightProbeGrid){let e=v.lightProbeGrid;E.probesSH.value=e.texture,E.probesMin.value.copy(e.boundingBox.min),E.probesMax.value.copy(e.boundingBox.max),E.probesResolution.value.copy(e.resolution)}bc.upload(P,Et(v),E,ze)}if(r.isShaderMaterial&&r.uniformsNeedUpdate===!0&&(bc.upload(P,Et(v),E,ze),r.uniformsNeedUpdate=!1),r.isSpriteMaterial&&T.setValue(P,`center`,i.center),T.setValue(P,`modelViewMatrix`,i.modelViewMatrix),T.setValue(P,`normalMatrix`,i.normalMatrix),T.setValue(P,`modelMatrix`,i.matrixWorld),r.uniformsGroups!==void 0){let e=r.uniformsGroups;for(let t=0,n=e.length;t<n;t++){let n=e[t];st.update(n,x),st.bind(n,x)}}return x}function At(e,t){e.ambientLightColor.needsUpdate=t,e.lightProbe.needsUpdate=t,e.directionalLights.needsUpdate=t,e.directionalLightShadows.needsUpdate=t,e.pointLights.needsUpdate=t,e.pointLightShadows.needsUpdate=t,e.spotLights.needsUpdate=t,e.spotLightShadows.needsUpdate=t,e.rectAreaLights.needsUpdate=t,e.hemisphereLights.needsUpdate=t}function jt(e){return e.isMeshLambertMaterial||e.isMeshToonMaterial||e.isMeshPhongMaterial||e.isMeshStandardMaterial||e.isShadowMaterial||e.isShaderMaterial&&e.lights===!0}this.getActiveCubeFace=function(){return le},this.getActiveMipmapLevel=function(){return ue},this.getRenderTarget=function(){return N},this.setRenderTargetTextures=function(e,t,n){let r=I.get(e);r.__autoAllocateDepthBuffer=e.resolveDepthBuffer===!1,r.__autoAllocateDepthBuffer===!1&&(r.__useRenderToTexture=!1),I.get(e.texture).__webglTexture=t,I.get(e.depthTexture).__webglTexture=r.__autoAllocateDepthBuffer?void 0:n,r.__hasExternalTextures=!0},this.setRenderTargetFramebuffer=function(e,t){let n=I.get(e);n.__webglFramebuffer=t,n.__useDefaultFramebuffer=t===void 0},this.setRenderTarget=function(e,t=0,n=0){N=e,le=t,ue=n;let r=null,i=!1,a=!1;if(e){let o=I.get(e);if(o.__useDefaultFramebuffer!==void 0){F.bindFramebuffer(P.FRAMEBUFFER,o.__webglFramebuffer),pe.copy(e.viewport),me.copy(e.scissor),he=e.scissorTest,F.viewport(pe),F.scissor(me),F.setScissorTest(he),de=-1;return}else if(o.__webglFramebuffer===void 0)ze.setupRenderTarget(e);else if(o.__hasExternalTextures)ze.rebindTextures(e,I.get(e.texture).__webglTexture,I.get(e.depthTexture).__webglTexture);else if(e.depthBuffer){let t=e.depthTexture;if(o.__boundDepthTexture!==t){if(t!==null&&I.has(t)&&(e.width!==t.image.width||e.height!==t.image.height))throw Error(`THREE.WebGLRenderer: Attached DepthTexture is initialized to the incorrect size.`);ze.setupDepthRenderbuffer(e)}}let s=e.texture;(s.isData3DTexture||s.isDataArrayTexture||s.isCompressedArrayTexture)&&(a=!0);let c=I.get(e).__webglFramebuffer;e.isWebGLCubeRenderTarget?(r=Array.isArray(c[t])?c[t][n]:c[t],i=!0):r=e.samples>0&&ze.useMultisampledRTT(e)===!1?I.get(e).__webglMultisampledFramebuffer:Array.isArray(c)?c[n]:c,pe.copy(e.viewport),me.copy(e.scissor),he=e.scissorTest}else pe.copy(Ce).multiplyScalar(be).floor(),me.copy(we).multiplyScalar(be).floor(),he=Te;if(n!==0&&(r=oe),F.bindFramebuffer(P.FRAMEBUFFER,r)&&F.drawBuffers(e,r),F.viewport(pe),F.scissor(me),F.setScissorTest(he),i){let r=I.get(e.texture);P.framebufferTexture2D(P.FRAMEBUFFER,P.COLOR_ATTACHMENT0,P.TEXTURE_CUBE_MAP_POSITIVE_X+t,r.__webglTexture,n)}else if(a){let r=t;for(let t=0;t<e.textures.length;t++){let i=I.get(e.textures[t]);P.framebufferTextureLayer(P.FRAMEBUFFER,P.COLOR_ATTACHMENT0+t,i.__webglTexture,n,r)}}else if(e!==null&&n!==0){let t=I.get(e.texture);P.framebufferTexture2D(P.FRAMEBUFFER,P.COLOR_ATTACHMENT0,P.TEXTURE_2D,t.__webglTexture,n)}de=-1},this.readRenderTargetPixels=function(e,t,n,r,i,a,o,s=0){if(!(e&&e.isWebGLRenderTarget)){R(`WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.`);return}let c=I.get(e).__webglFramebuffer;if(e.isWebGLCubeRenderTarget&&o!==void 0&&(c=c[o]),c){F.bindFramebuffer(P.FRAMEBUFFER,c);try{let o=e.textures[s],c=o.format,l=o.type;if(e.textures.length>1&&P.readBuffer(P.COLOR_ATTACHMENT0+s),!Le.textureFormatReadable(c)){R(`WebGLRenderer.readRenderTargetPixels: renderTarget is not in RGBA or implementation defined format.`);return}if(!Le.textureTypeReadable(l)){R(`WebGLRenderer.readRenderTargetPixels: renderTarget is not in UnsignedByteType or implementation defined type.`);return}t>=0&&t<=e.width-r&&n>=0&&n<=e.height-i&&P.readPixels(t,n,r,i,it.convert(c),it.convert(l),a)}finally{let e=N===null?null:I.get(N).__webglFramebuffer;F.bindFramebuffer(P.FRAMEBUFFER,e)}}},this.readRenderTargetPixelsAsync=async function(e,t,n,r,i,a,o,s=0){if(!(e&&e.isWebGLRenderTarget))throw Error(`THREE.WebGLRenderer.readRenderTargetPixels: renderTarget is not THREE.WebGLRenderTarget.`);let c=I.get(e).__webglFramebuffer;if(e.isWebGLCubeRenderTarget&&o!==void 0&&(c=c[o]),c)if(t>=0&&t<=e.width-r&&n>=0&&n<=e.height-i){F.bindFramebuffer(P.FRAMEBUFFER,c);let o=e.textures[s],l=o.format,u=o.type;if(e.textures.length>1&&P.readBuffer(P.COLOR_ATTACHMENT0+s),!Le.textureFormatReadable(l))throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in RGBA or implementation defined format.`);if(!Le.textureTypeReadable(u))throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: renderTarget is not in UnsignedByteType or implementation defined type.`);let d=P.createBuffer();P.bindBuffer(P.PIXEL_PACK_BUFFER,d),P.bufferData(P.PIXEL_PACK_BUFFER,a.byteLength,P.STREAM_READ),P.readPixels(t,n,r,i,it.convert(l),it.convert(u),0);let f=N===null?null:I.get(N).__webglFramebuffer;F.bindFramebuffer(P.FRAMEBUFFER,f);let p=P.fenceSync(P.SYNC_GPU_COMMANDS_COMPLETE,0);return P.flush(),await ot(P,p,4),P.bindBuffer(P.PIXEL_PACK_BUFFER,d),P.getBufferSubData(P.PIXEL_PACK_BUFFER,0,a),P.deleteBuffer(d),P.deleteSync(p),a}else throw Error(`THREE.WebGLRenderer.readRenderTargetPixelsAsync: requested read bounds are out of range.`)},this.copyFramebufferToTexture=function(e,t=null,n=0){let r=2**-n,i=Math.floor(e.image.width*r),a=Math.floor(e.image.height*r),o=t===null?0:t.x,s=t===null?0:t.y;ze.setTexture2D(e,0),P.copyTexSubImage2D(P.TEXTURE_2D,n,0,0,o,s,i,a),F.unbindTexture()},this.copyTextureToTexture=function(e,t,n=null,r=null,i=0,a=0){let o,s,c,l,u,d,f,p,m,h=e.isCompressedTexture?e.mipmaps[a]:e.image;if(n!==null)o=n.max.x-n.min.x,s=n.max.y-n.min.y,c=n.isBox3?n.max.z-n.min.z:1,l=n.min.x,u=n.min.y,d=n.isBox3?n.min.z:0;else{let t=2**-i;o=Math.floor(h.width*t),s=Math.floor(h.height*t),c=e.isDataArrayTexture?h.depth:e.isData3DTexture?Math.floor(h.depth*t):1,l=0,u=0,d=0}r===null?(f=0,p=0,m=0):(f=r.x,p=r.y,m=r.z);let g=it.convert(t.format),_=it.convert(t.type),v;t.isData3DTexture?(ze.setTexture3D(t,0),v=P.TEXTURE_3D):t.isDataArrayTexture||t.isCompressedArrayTexture?(ze.setTexture2DArray(t,0),v=P.TEXTURE_2D_ARRAY):(ze.setTexture2D(t,0),v=P.TEXTURE_2D),F.activeTexture(P.TEXTURE0),F.pixelStorei(P.UNPACK_FLIP_Y_WEBGL,t.flipY),F.pixelStorei(P.UNPACK_PREMULTIPLY_ALPHA_WEBGL,t.premultiplyAlpha),F.pixelStorei(P.UNPACK_ALIGNMENT,t.unpackAlignment);let y=F.getParameter(P.UNPACK_ROW_LENGTH),b=F.getParameter(P.UNPACK_IMAGE_HEIGHT),x=F.getParameter(P.UNPACK_SKIP_PIXELS),S=F.getParameter(P.UNPACK_SKIP_ROWS),C=F.getParameter(P.UNPACK_SKIP_IMAGES);F.pixelStorei(P.UNPACK_ROW_LENGTH,h.width),F.pixelStorei(P.UNPACK_IMAGE_HEIGHT,h.height),F.pixelStorei(P.UNPACK_SKIP_PIXELS,l),F.pixelStorei(P.UNPACK_SKIP_ROWS,u),F.pixelStorei(P.UNPACK_SKIP_IMAGES,d);let w=e.isDataArrayTexture||e.isData3DTexture,T=t.isDataArrayTexture||t.isData3DTexture;if(e.isDepthTexture){let n=I.get(e),r=I.get(t),h=I.get(n.__renderTarget),g=I.get(r.__renderTarget);F.bindFramebuffer(P.READ_FRAMEBUFFER,h.__webglFramebuffer),F.bindFramebuffer(P.DRAW_FRAMEBUFFER,g.__webglFramebuffer);for(let n=0;n<c;n++)w&&(P.framebufferTextureLayer(P.READ_FRAMEBUFFER,P.COLOR_ATTACHMENT0,I.get(e).__webglTexture,i,d+n),P.framebufferTextureLayer(P.DRAW_FRAMEBUFFER,P.COLOR_ATTACHMENT0,I.get(t).__webglTexture,a,m+n)),P.blitFramebuffer(l,u,o,s,f,p,o,s,P.DEPTH_BUFFER_BIT,P.NEAREST);F.bindFramebuffer(P.READ_FRAMEBUFFER,null),F.bindFramebuffer(P.DRAW_FRAMEBUFFER,null)}else if(i!==0||e.isRenderTargetTexture||I.has(e)){let n=I.get(e),r=I.get(t);F.bindFramebuffer(P.READ_FRAMEBUFFER,se),F.bindFramebuffer(P.DRAW_FRAMEBUFFER,ce);for(let e=0;e<c;e++)w?P.framebufferTextureLayer(P.READ_FRAMEBUFFER,P.COLOR_ATTACHMENT0,n.__webglTexture,i,d+e):P.framebufferTexture2D(P.READ_FRAMEBUFFER,P.COLOR_ATTACHMENT0,P.TEXTURE_2D,n.__webglTexture,i),T?P.framebufferTextureLayer(P.DRAW_FRAMEBUFFER,P.COLOR_ATTACHMENT0,r.__webglTexture,a,m+e):P.framebufferTexture2D(P.DRAW_FRAMEBUFFER,P.COLOR_ATTACHMENT0,P.TEXTURE_2D,r.__webglTexture,a),i===0?T?P.copyTexSubImage3D(v,a,f,p,m+e,l,u,o,s):P.copyTexSubImage2D(v,a,f,p,l,u,o,s):P.blitFramebuffer(l,u,o,s,f,p,o,s,P.COLOR_BUFFER_BIT,P.NEAREST);F.bindFramebuffer(P.READ_FRAMEBUFFER,null),F.bindFramebuffer(P.DRAW_FRAMEBUFFER,null)}else T?e.isDataTexture||e.isData3DTexture?P.texSubImage3D(v,a,f,p,m,o,s,c,g,_,h.data):t.isCompressedArrayTexture?P.compressedTexSubImage3D(v,a,f,p,m,o,s,c,g,h.data):P.texSubImage3D(v,a,f,p,m,o,s,c,g,_,h):e.isDataTexture?P.texSubImage2D(P.TEXTURE_2D,a,f,p,o,s,g,_,h.data):e.isCompressedTexture?P.compressedTexSubImage2D(P.TEXTURE_2D,a,f,p,h.width,h.height,g,h.data):P.texSubImage2D(P.TEXTURE_2D,a,f,p,o,s,g,_,h);F.pixelStorei(P.UNPACK_ROW_LENGTH,y),F.pixelStorei(P.UNPACK_IMAGE_HEIGHT,b),F.pixelStorei(P.UNPACK_SKIP_PIXELS,x),F.pixelStorei(P.UNPACK_SKIP_ROWS,S),F.pixelStorei(P.UNPACK_SKIP_IMAGES,C),a===0&&t.generateMipmaps&&P.generateMipmap(v),F.unbindTexture()},this.initRenderTarget=function(e){I.get(e).__webglFramebuffer===void 0&&ze.setupRenderTarget(e)},this.initTexture=function(e){e.isCubeTexture?ze.setTextureCube(e,0):e.isData3DTexture?ze.setTexture3D(e,0):e.isDataArrayTexture||e.isCompressedArrayTexture?ze.setTexture2DArray(e,0):ze.setTexture2D(e,0),F.unbindTexture()},this.resetState=function(){le=0,ue=0,N=null,F.reset(),at.reset()},typeof __THREE_DEVTOOLS__<`u`&&__THREE_DEVTOOLS__.dispatchEvent(new CustomEvent(`observe`,{detail:this}))}get coordinateSystem(){return Xe}get outputColorSpace(){return this._outputColorSpace}set outputColorSpace(e){this._outputColorSpace=e;let t=this.getContext();t.drawingBufferColorSpace=wt._getDrawingBufferColorSpace(e),t.unpackColorSpace=wt._getUnpackColorSpace()}},Ul=class extends Error{},Wl=1e7,Gl=36e3,q=(e,t,n,r=!1)=>({key:e,label:t,type:`length`,default:n,min:r?-1e7:0,max:Wl}),J=(e,t,n,r,i)=>({key:e,label:t,type:`integer`,default:n,min:r,max:i}),Y=(e,t,n)=>({key:e,label:t,type:`boolean`,default:n}),Kl=(e,t,n)=>({key:e,label:t,type:`angle`,default:n,min:-36e3,max:Gl}),X=(e,t,n,r,i)=>({key:e,label:t,type:`number`,default:n,min:r,max:i}),ql=(e,t,n,r)=>({key:e,label:t,type:`choice`,default:r,options:n}),Jl=(e,t,n)=>({key:e,label:t,type:`color`,default:n}),Yl=/^#[0-9a-f]{6}$/;function Xl(e,t){if(e.type===`boolean`)return typeof t==`boolean`?t:!!e.default;if(e.type===`choice`)return e.options?.some(([e])=>e===t)?t:e.default;if(e.type===`color`)return typeof t==`string`&&Yl.test(t)?t:e.default;if(e.type===`string`)return typeof t==`string`&&[...t].length<=(e.max??1e3)&&!/[\u0000-\u0009\u000b-\u001f\u007f]/.test(t)?t:e.default;if(typeof t!=`number`||!Number.isFinite(t))return e.default;let n=e.type===`integer`?Math.round(t):t;return Math.min(e.max??1/0,Math.max(e.min??-1/0,n))}function Zl(e,t){let n={};for(let r of e){let e=t[r.key];if(e===void 0){n[r.key]=r.default;continue}let i=Xl(r,e);if(i!==e)throw new Ul(`The parameter ${r.key} is out of range.`);n[r.key]=i}let r=new Set(e.map(e=>e.key));return{params:n,extra:Object.fromEntries(Object.entries(t).filter(([e])=>!r.has(e)))}}var Ql=e=>Object.fromEntries(e.map(e=>[e.key,e.default])),Z=(e,t)=>{let n=e[t];return typeof n==`number`?n:0},Q=(e,t)=>e[t]===!0,$l=(e,t)=>{let n=e[t];return typeof n==`string`&&Yl.test(n)?Number.parseInt(n.slice(1),16):0},eu=(e,t)=>{let n=e[t];return typeof n==`string`?n:``},tu=e=>`channel_${e}`,nu=Array.from({length:100},(e,t)=>X(tu(t+1),`Channel ${t+1}`,0,-100,200));function ru(e){if(!e?.length)return nu;let t=new Map(e.map(e=>[e.slot,e.name]));return nu.map((e,n)=>t.has(n+1)?{...e,label:`${n+1}: ${t.get(n+1)}`}:e)}function iu(e,t,n){if(!t?.length)return{mesh:e};let r=e.positions.length,i=[],a;for(let o of t){if(o.deltas.length!==r){i.push(`${o.slot} (${o.name})`);continue}let t=Z(n,tu(o.slot))/100;if(t!==0){a??=e.positions.slice();for(let e=0;e<r;e+=1)a[e]=a[e]+t*o.deltas[e]}}let o=a?{...e,positions:a}:e;if(i.length===0)return{mesh:o};let s=i.length>1;return{mesh:o,note:`Channel${s?`s`:``} ${i.join(`, `)} ${s?`were`:`was`} made for a mesh with ${s?`other`:`another`} vertex count, so ${s?`they are`:`it is`} left out.`}}var au=(e,t)=>e.materialIds?.[t]??1,ou=65535,su=class{#e=[];#t=[0];#n=[];#r=[];#i=[];vertex(e,t,n){return this.#e.push(e,t,n),this.#e.length/3-1}face(e,t,n=1){let r=e.filter((t,n)=>t!==e[(n+e.length-1)%e.length]);r.length<3||(this.#n.push(...r),this.#t.push(this.#n.length),this.#r.push(t>>>0),this.#i.push(n))}build(){return{positions:new Float32Array(this.#e),faceStarts:new Uint32Array(this.#t),faceVertices:new Uint32Array(this.#n),smoothing:new Uint32Array(this.#r),...this.#i.some(e=>e!==1)?{materialIds:new Uint32Array(this.#i)}:{}}}},cu=e=>e.faceStarts.length-1,lu=e=>e.positions.length/3;function uu(e,t){let{positions:n,faceStarts:r,faceVertices:i}=e,a=0,o=0,s=0,c=r[t],l=r[t+1];for(let e=c;e<l;e+=1){let t=i[e]*3,r=i[e+1===l?c:e+1]*3;a+=(n[t+1]-n[r+1])*(n[t+2]+n[r+2]),o+=(n[t+2]-n[r+2])*(n[t]+n[r]),s+=(n[t]-n[r])*(n[t+1]+n[r+1])}return[a,o,s]}function du(e){let{faceStarts:t}=e,n=0;for(let r=0;r<cu(e);r+=1)n+=t[r+1]-t[r]-2;let r=new Uint32Array(n*3),i=0;for(let n=0;n<cu(e);n+=1){let a=t[n],o=t[n+1],s=o-a>3?fu(e,n):void 0;if(!s){for(let e=a+1;e<o-1;e+=1)r[i++]=a,r[i++]=e,r[i++]=e+1;continue}let c=0;for(let[e,t,n]of sa.triangulateShape(s.points,[])){if(c===o-a-2)break;let[l,u]=[s.points[e].x,s.points[e].y],[d,f]=[s.points[t].x,s.points[t].y],[p,m]=[s.points[n].x,s.points[n].y],h=(d-l)*(m-u)-(f-u)*(p-l);r[i++]=a+e,r[i++]=a+(h*s.winding>=0?t:n),r[i++]=a+(h*s.winding>=0?n:t),c+=1}for(;c<o-a-2;c+=1)r[i++]=a,r[i++]=a,r[i++]=a}return r}function fu(e,t){let{positions:n,faceStarts:r,faceVertices:i}=e,a=r[t],o=r[t+1]-a,s=uu(e,t),[c,l,u]=s.map(Math.abs),[d,f,p]=u>=c&&u>=l?[0,1,2]:c>=l?[1,2,0]:[2,0,1],m=s[p]>=0?1:-1,h=1e-12*Math.abs(s[p]),g=e=>n[i[a+e%o]*3+d],_=e=>n[i[a+e%o]*3+f],v=!1;for(let e=0;!v&&e<o;e+=1)v=((g(e+1)-g(e))*(_(e+2)-_(e+1))-(_(e+1)-_(e))*(g(e+2)-g(e+1)))*m<-h;if(v)return{points:Array.from({length:o},(e,t)=>new B(g(t),_(t))),winding:m}}function pu(e){let t=cu(e),n=new Float32Array(t*3);for(let r=0;r<t;r+=1)n.set(uu(e,r),r*3);let r=lu(e),i=new Uint32Array(r+1);for(let t of e.faceVertices)i[t+1]+=1;for(let e=0;e<r;e+=1)i[e+1]+=i[e];let a=new Uint32Array(e.faceVertices.length),o=i.slice(0,r);for(let n=0;n<t;n+=1)for(let t=e.faceStarts[n];t<e.faceStarts[n+1];t+=1)a[o[e.faceVertices[t]]++]=n;let s=new Float32Array(e.faceVertices.length*3);for(let r=0;r<t;r+=1){let t=e.smoothing[r];for(let o=e.faceStarts[r];o<e.faceStarts[r+1];o+=1){let c=n[r*3],l=n[r*3+1],u=n[r*3+2];if(t!==0){c=0,l=0,u=0;let r=e.faceVertices[o];for(let o=i[r];o<i[r+1];o+=1){let r=a[o];(e.smoothing[r]&t)!==0&&(c+=n[r*3],l+=n[r*3+1],u+=n[r*3+2])}}let d=Math.hypot(c,l,u)||1;s[o*3]=c/d,s[o*3+1]=l/d,s[o*3+2]=u/d}}return s}function mu(e){let t=[1/0,1/0,1/0],n=[-1/0,-1/0,-1/0];for(let r=0;r<e.positions.length;r+=3)for(let i=0;i<3;i+=1){let a=e.positions[r+i];a<t[i]&&(t[i]=a),a>n[i]&&(n[i]=a)}return lu(e)?{min:t,max:n}:{min:[0,0,0],max:[0,0,0]}}function hu(e){let t=e.positions.slice();for(let e=2;e<t.length;e+=3)t[e]=-t[e]||0;let n=e.faceVertices.slice();for(let t=0;t<cu(e);t+=1)n.subarray(e.faceStarts[t],e.faceStarts[t+1]).reverse();return{...e,positions:t,faceVertices:n}}var gu=new WeakMap;function _u(e){let t=gu.get(e.faceVertices);if(t?.starts===e.faceStarts)return t.key;let n=2166136261,r=e=>{n=Math.imul(n^e,16777619)};for(let t of e.faceStarts)r(t);for(let t of e.faceVertices)r(t);let i=n>>>0;return gu.set(e.faceVertices,{starts:e.faceStarts,key:i}),i}var vu={type:`box`,axis:2,uTile:1,vTile:1},yu={0:[1,2],1:[2,0],2:[0,1]},bu={"0+":[1,!1,2],"0-":[1,!0,2],"1+":[0,!0,2],"1-":[0,!1,2],"2+":[0,!1,1],"2-":[0,!0,1]};function xu(e,t){return{...e,uvs:Su(e,t)}}function Su(e,t){let{min:n,max:r}=mu(e),i=[0,1,2].map(e=>Math.max(1e-9,r[e]-n[e])),a=[0,1,2].map(e=>(n[e]+r[e])/2),o=e.positions,s=new Float32Array(e.faceVertices.length*2),c=t.axis,[l,u]=yu[c],d=(e,t,a=!1)=>(a?r[e]-t:t-n[e])/i[e];for(let n=0;n<cu(e);n+=1){let r=e.faceStarts[n],i=e.faceStarts[n+1],f=t.type,p=[l,!1,u];if(f===`box`||f===`cylindrical`&&t.caps){let t=uu(e,n),r=[0,1,2].reduce((e,n)=>Math.abs(t[n])>Math.abs(t[e])?n:e,0);f===`box`?(p=bu[`${r}${t[r]<0?`-`:`+`}`],f=`planar`):r===c&&Math.abs(t[c])>.7*Math.hypot(...t)&&(f=`planar`)}for(let t=r;t<i;t+=1){let n=e.faceVertices[t]*3,r,i;if(f===`planar`)r=d(p[0],o[n+p[0]],p[1]),i=d(p[2],o[n+p[2]]);else{let e=o[n+l]-a[l],t=o[n+u]-a[u];if(r=e===0&&t===0?NaN:Math.atan2(t,e)/(2*Math.PI)+.5,f===`cylindrical`)i=d(c,o[n+c]);else{let r=o[n+c]-a[c];i=.5+Math.asin(Math.max(-1,Math.min(1,r/(Math.hypot(e,t,r)||1))))/Math.PI}}s[t*2]=r,s[t*2+1]=i}f!==`planar`&&Cu(s,r,i)}for(let e=0;e<s.length;e+=2)s[e]=s[e]*t.uTile,s[e+1]=s[e+1]*t.vTile;return s}function Cu(e,t,n){let r=1/0,i=-1/0;for(let a=t;a<n;a+=1){let t=e[a*2];Number.isNaN(t)||(r=Math.min(r,t),i=Math.max(i,t))}if(!Number.isFinite(r)){for(let r=t;r<n;r+=1)e[r*2]=.5;return}let a=0,o=0;for(let s=t;s<n;s+=1){let t=e[s*2];if(Number.isNaN(t))continue;let n=i-r>.5&&t<.5?t+1:t;e[s*2]=n,a+=n,o+=1}for(let r=t;r<n;r+=1)Number.isNaN(e[r*2])&&(e[r*2]=a/o)}var wu=[`corner`,`smooth`,`bezier`,`bezier_corner`],Tu=[0,0,0],Eu=1e-9,Du=Math.PI/60,Ou=.001,ku=(e,t)=>[e[0]+t[0],e[1]+t[1],e[2]+t[2]],Au=(e,t)=>[e[0]-t[0],e[1]-t[1],e[2]-t[2]],ju=(e,t)=>[e[0]*t,e[1]*t,e[2]*t],Mu=(e,t)=>e[0]*t[0]+e[1]*t[1]+e[2]*t[2],Nu=e=>Math.hypot(e[0],e[1],e[2]),Pu=e=>e===`bezier`||e===`bezier_corner`;function Fu(e,t,n=Tu,r=Tu){return Pu(e)?{type:e,point:t,in:n,out:r}:{type:e,point:t,in:Tu,out:Tu}}var Iu=e=>e.knots.length<2?0:e.closed?e.knots.length:e.knots.length-1;function Lu(e,t){let{knots:n,closed:r}=e,i=n.length;return i<2?[void 0,void 0]:[t>0?n[t-1]:r?n[i-1]:void 0,t<i-1?n[t+1]:r?n[0]:void 0]}function Ru(e,t){let n=e.knots[t];if(Pu(n.type))return n;if(n.type===`corner`)return{in:Tu,out:Tu};let[r,i]=Lu(e,t),a=n.point;if(r&&i){let e=Au(i.point,r.point),t=Nu(e);if(t<Eu)return{in:Tu,out:Tu};let n=ju(e,1/t);return{in:ju(n,-Nu(Au(a,r.point))/3),out:ju(n,Nu(Au(i.point,a))/3)}}return i?{in:Tu,out:ju(Au(i.point,a),1/3)}:r?{in:ju(Au(r.point,a),1/3),out:Tu}:{in:Tu,out:Tu}}function zu(e,t){let n=(t+1)%e.knots.length,r=e.knots[t],i=e.knots[n];return[r.point,ku(r.point,Ru(e,t).out),ku(i.point,Ru(e,n).in),i.point]}function Bu(e,t){let n=1-t,r=n*n*n,i=3*n*n*t,a=3*n*t*t,o=t*t*t;return[0,1,2].map(t=>r*e[0][t]+i*e[1][t]+a*e[2][t]+o*e[3][t])}function Vu(e,t){let n=1-t,r=3*n*n,i=6*n*t,a=3*t*t;return[0,1,2].map(t=>r*(e[1][t]-e[0][t])+i*(e[2][t]-e[1][t])+a*(e[3][t]-e[2][t]))}function Hu(e){for(let t of[e[1],e[2],e[3]]){let n=Au(t,e[0]);if(Nu(n)>Eu)return n}return Tu}function Uu(e){for(let t of[e[2],e[1],e[0]]){let n=Au(e[3],t);if(Nu(n)>Eu)return n}return Tu}function Wu(e,t){let n=Nu(e),r=Nu(t);return n<Eu||r<Eu?0:Math.acos(Math.max(-1,Math.min(1,Mu(e,t)/(n*r))))}function Gu(e){let t=Au(e[3],e[0]),n=Nu(t);if(n<Eu)return Nu(Au(e[1],e[0]))<Eu&&Nu(Au(e[2],e[3]))<Eu;for(let r of[e[1],e[2]]){let i=Au(r,e[0]),a=Mu(i,t)/n;if(a<-n*1e-9||a>n*1.000000001||Nu(Au(i,ju(t,a/n)))>n*1e-6)return!1}return!0}function Ku(e,t){if((t.optimize||t.adaptive)&&Gu(e))return 0;if(!t.adaptive)return Math.max(0,Math.min(100,Math.round(t.steps)));let n=0,r=Vu(e,0);for(let t=1;t<=16;t+=1){let i=Vu(e,t/16);n+=Wu(r,i),r=i}return Math.min(100,Math.max(0,Math.ceil(n/Du)-1))}function qu(e,t,n){let r=Iu(e);if(r===0)return;let i=[],a=[],o=[],s=Array.from({length:r},(t,n)=>zu(e,n));for(let t=0;t<r;t+=1){let c=s[t];o.push(i.length/3);let l=t>0?s[t-1]:e.closed?s[r-1]:void 0;i.push(...c[0]),a.push(l&&Wu(Uu(l),Hu(c))>Ou?1:0);let u=Ku(c,n);for(let e=1;e<=u;e+=1)i.push(...Bu(c,e/(u+1))),a.push(0)}return e.closed||(i.push(...e.knots.at(-1).point),a.push(0)),o.push(i.length/3),{spline:t,closed:e.closed,points:new Float32Array(i),sharp:Uint8Array.from(a),starts:Uint32Array.from(o)}}function Ju(e,t){return e.splines.flatMap((e,n)=>qu(e,n,t)??[])}function Yu(e){let t=[1/0,1/0,1/0],n=[-1/0,-1/0,-1/0];for(let{points:r}of e)for(let e=0;e<r.length;e+=3)for(let i=0;i<3;i+=1){let a=r[e+i];a<t[i]&&(t[i]=a),a>n[i]&&(n[i]=a)}return t[0]===1/0?void 0:{min:t,max:n}}function Xu(e){return{closed:e.closed,knots:[...e.knots].reverse().map(e=>Fu(e.type,e.point,e.out,e.in))}}function Zu(e){let t=0;for(let n=0,r=e.length-1;n<e.length;r=n,n+=1)t+=e[r][0]*e[n][1]-e[n][0]*e[r][1];return t/2}function Qu(e,t){let n=!1;for(let r=0,i=t.length-1;r<t.length;i=r,r+=1){let[a,o]=t[i],[s,c]=t[r];o>e[1]!=c>e[1]&&e[0]<a+(e[1]-o)*(s-a)/(c-o)&&(n=!n)}return n}function $u(e){let{areas:t,hole:n}=td(e);return e.map((e,r)=>t[r]!==0&&t[r]>0===n[r])}function ed(e){let{areas:t,outlines:n,holes:r}=td(e),i=(n,r)=>{let i=e[n].map((e,t)=>[n,t]);return t[n]>0===r?i:i.reverse()},a=t=>e[t[0]][t[1]];return n.flatMap(e=>{let t=(r.get(e)??[]).map(e=>i(e,!1));t.sort((e,t)=>rd(t,a)-rd(e,a));let n=i(e,!0);for(let e of t)n&&=id(n,e,a);return n?[n]:sd(i(e,!0),t,a)})}function td(e){let t=e.map(e=>{let t=e.length>=3?Zu(e):0;return Math.abs(t)>1e-12?t:0}),n=t.map(e=>e!==0),r=e.map(e=>{let t=e.map(e=>e[0]),n=e.map(e=>e[1]);return[Math.min(...t),Math.min(...n),Math.max(...t),Math.max(...n)]}),i=(t,n)=>{let i=e[n],[a,o,s,c]=r[n],[l,u,d,f]=r[t];if(a<l-1e-9||o<u-1e-9||s>d+1e-9||c>f+1e-9)return!1;for(let n of i)if(!nd(n,e[t]))return Qu(n,e[t]);return!1},a=e.map((t,r)=>n[r]?e.flatMap((e,t)=>t!==r&&n[t]&&i(t,r)?[t]:[]):[]),o=new Map,s=[],c=e.map(()=>!1);for(let r=0;r<e.length;r+=1){if(!n[r])continue;let e=a[r].length;if(e%2==0){s.push(r);continue}c[r]=!0;let i=a[r].filter(t=>a[t].length===e-1).sort((e,n)=>Math.abs(t[e])-Math.abs(t[n]))[0];i!==void 0&&o.set(i,[...o.get(i)??[],r])}return{areas:t,outlines:s,holes:o,hole:c}}function nd(e,t){for(let n=0,r=t.length-1;n<t.length;r=n,n+=1){let[i,a]=t[r],[o,s]=t[n],c=o-i,l=s-a,u=c*c+l*l,d=u===0?0:Math.max(0,Math.min(1,((e[0]-i)*c+(e[1]-a)*l)/u));if(Math.hypot(e[0]-(i+c*d),e[1]-(a+l*d))<1e-9)return!0}return!1}var rd=(e,t)=>Math.max(...e.map(e=>t(e)[0]));function id(e,t,n){let r=0;t.forEach((e,i)=>{n(e)[0]>n(t[r])[0]&&(r=i)});let[i,a]=n(t[r]),o;for(let t=0;t<e.length;t+=1){let[r,s]=n(e[t]),[c,l]=n(e[(t+1)%e.length]);if(s>a==l>a)continue;let u=r+(a-s)*(c-r)/(l-s);u>=i&&(!o||u<o.x)&&(o={x:u,edge:t})}if(!o)return;let s=o.edge,c=(o.edge+1)%e.length,l=n(e[s])[0]>n(e[c])[0]?s:c,[u,d]=n(e[l]),f=1/0;for(let t=0;t<e.length;t+=1){if(t===l)continue;let[r,s]=n(e[t]);if(!od(r,s,i,a,o.x,a,u,d)||!ad(e,t,n))continue;let c=Math.atan2(Math.abs(s-a),r-i);c<f&&(f=c,l=t)}return[...e.slice(0,l+1),...t.slice(r),...t.slice(0,r),t[r],e[l],...e.slice(l+1)]}function ad(e,t,n){let[r,i]=n(e[(t+e.length-1)%e.length]),[a,o]=n(e[t]),[s,c]=n(e[(t+1)%e.length]);return(a-r)*(c-o)-(o-i)*(s-a)<0}function od(e,t,n,r,i,a,o,s){let c=(e-i)*(r-a)-(n-i)*(t-a),l=(e-o)*(a-s)-(i-o)*(t-s),u=(e-n)*(s-r)-(o-n)*(t-r);return!((c<0||l<0||u<0)&&(c>0||l>0||u>0))}function sd(e,t,n){let r=e=>new B(...n(e)),i=e.map(r),a=t.map(e=>e.map(r)),o=sa.triangulateShape(i,a),s=[e.slice(0,i.length),...t.map((e,t)=>e.slice(0,a[t].length))].flat();return o.map(e=>{let[t,r,i]=e.map(e=>s[e]),[a,o]=n(t),[c,l]=n(r),[u,d]=n(i);return(c-a)*(d-o)-(l-o)*(u-a)>=0?[t,r,i]:[t,i,r]})}var cd=Math.PI/180,ld=4,ud=(e,t)=>[e.points[t*3],e.points[t*3+1],e.points[t*3+2]],dd=e=>e.points.length/3,fd=e=>Array.from({length:dd(e)},(t,n)=>[e.points[n*3],e.points[n*3+1]]);function pd(e,t,n=0){let r=dd(e),i=e.closed?r:r-1;if(!t)return Array(i).fill(0);let a=0;if(e.closed){for(let t=0;t<r;t+=1)if(e.sharp[t]){a=t;break}}let o=Array(i).fill(0),s=0;for(let t=0;t<i;t+=1){let n=(a+t)%i;t>0&&e.sharp[n]&&(s+=1),o[n]=s}let c=s+1;return o.map(t=>(e.closed&&c>1&&c%2==1&&t===c-1?4:1<<t%2)<<n)}function md(e,t,n,r,i,a){let o=n.length;for(let s=0;s<(t.closed?o:o-1);s+=1){let t=(s+1)%o,c=[n[s],n[t],r[t],r[s]];e.face(a?c.reverse():c,i[s])}}function hd(e,t,n,r){for(let i of ed(t)){let t=i.map(([e,t])=>n[e][t]);e.face(r?t:t.reverse(),0)}}function gd(e,t){return t.map(([t,n,r])=>e.vertex(t,n,r))}var _d=e=>Array.from({length:dd(e)},(t,n)=>ud(e,n));function vd(e){let t=new su,n=e.filter(e=>e.closed);return hd(t,n.map(fd),n.map(e=>gd(t,_d(e))),!0),t.build()}function yd(e,t){let n=new su,r=Math.abs(t.amount)<1e-12,i=r?0:Math.max(1,Math.round(t.segments)),a=e.filter(e=>e.closed).map(fd),o=$u(a),s=[],c=[];for(let a of e){let e=_d(a),l=Array.from({length:i+1},(a,o)=>gd(n,e.map(([e,n,a])=>[e,n,a+(r?0:t.amount*o/i)]))),u=a.closed?s.length:-1;if(!r){let e=pd(a,t.smooth),r=(u>=0&&o[u])!==t.amount<0;for(let t=0;t<i;t+=1)md(n,a,l[t],l[t+1],e,r)}u>=0&&(s.push(l[0]),c.push(l[i]))}let l=t.amount>=0;return r?(t.capStart||t.capEnd)&&hd(n,a,c,!0):(t.capStart&&hd(n,a,s,!l),t.capEnd&&hd(n,a,c,l)),n.build()}var bd=(e,t)=>[e[1]*t[2]-e[2]*t[1],e[2]*t[0]-e[0]*t[2],e[0]*t[1]-e[1]*t[0]],xd=(e,t)=>e[0]*t[0]+e[1]*t[1]+e[2]*t[2],Sd=(e,t)=>[e[0]-t[0],e[1]-t[1],e[2]-t[2]];function Cd(e,t){let n=new su,r=Yu(e);if(!r)return n.build();let i=t.axis===`x`?[1,0,0]:t.axis===`y`?[0,1,0]:[0,0,1],a=+(t.axis===`x`),o=t.align===`min`?r.min[a]:t.align===`max`?r.max[a]:(r.min[a]+r.max[a])/2,s=t.axis===`x`?[0,o,0]:t.axis===`y`?[o,0,0]:[o,(r.min[1]+r.max[1])/2,0],c=Math.max(-360,Math.min(360,t.degrees)),l=Math.abs(c)>=359.999999999,u=Math.max(1,Math.round(t.segments)),d=c*cd/u,f=Math.hypot(r.max[0]-r.min[0],r.max[1]-r.min[1],r.max[2]-r.min[2]),p=e=>{let t=Sd(e,s),n=xd(t,i);return Sd(t,[i[0]*n,i[1]*n,i[2]*n])},m=(e,t)=>{let n=Sd(e,s),r=Math.cos(t),a=Math.sin(t),o=bd(i,n),c=xd(i,n)*(1-r);return[0,1,2].map(e=>s[e]+n[e]*r+o[e]*a+i[e]*c)},h=e.filter(e=>e.closed),g=h.map(fd),_=$u(g),v=[],y=[],b=[],x=e=>(b.push(e),n.vertex(...e)),S=[],C=e=>Math.sign(c)*bd(i,p(e))[2],w=e=>e.reduce((t,n)=>[t[0]+n[0]/e.length,t[1]+n[1]/e.length,t[2]+n[2]/e.length],[0,0,0]),T=0;for(let n of e){let e=_d(n),r=l?u:u+1,i=e.map(e=>t.weldCore&&Math.hypot(...p(e))<=f*1e-6?x(e):void 0),a=Array.from({length:r},(t,n)=>e.map((e,t)=>i[t]??x(m(e,d*n)))),o=pd(n,t.smooth),s=n.closed?_[T]!==C(w(e))<0:!1;for(let t=0;t<u;t+=1){let i=a[t],c=a[(t+1)%r];for(let t=0;t<(n.closed?e.length:e.length-1);t+=1){let r=(t+1)%e.length,a=[i[t],i[r],c[r],c[t]];S.push({corners:s?a.reverse():a,group:o[t],open:!n.closed})}}n.closed&&(v.push(a[0]),y.push(a[r-1]),T+=1)}let E=0;for(let e of S){if(!e.open)continue;let t=e.corners.map(e=>b[e]),n=[0,0,0];for(let e=0;e<t.length;e+=1)n=[0,1,2].map(r=>n[r]+bd(t[e],t[(e+1)%t.length])[r]);let r=t.reduce((e,n)=>[e[0]+n[0]/t.length,e[1]+n[1]/t.length,e[2]+n[2]/t.length],[0,0,0]);E+=xd(n,p(r))}for(let e of S)n.face((e.open&&E<0)===t.flip?e.corners:[...e.corners].reverse(),e.group);if(!l&&h.length){let e=C(w(_d(h[0])))>0;t.capStart&&hd(n,g,v,!e!==t.flip),t.capEnd&&hd(n,g,y,e!==t.flip)}return n.build()}function wd(e,t){let n=_d(e);if(t===0)return n;let r=n.length,i=(e,t)=>{let r=n[t][0]-n[e][0],i=n[t][1]-n[e][1],a=Math.hypot(r,i);return a>1e-12?[r/a,i/a]:void 0},a=t=>{for(let n=1;n<r;n+=1){let a=t-n;if(!e.closed&&a<0)return;let o=i((a+r)%r,(a+1+r)%r);if(o)return o}},o=t=>{for(let n=0;n<r-1;n+=1){let a=t+n;if(!e.closed&&a+1>=r)return;let o=i(a%r,(a+1)%r);if(o)return o}};return n.map((e,n)=>{let r=a(n),i=o(n),s=r&&[r[1],-r[0]],c=i&&[i[1],-i[0]],l=s??c,u=c??s;if(!l||!u)return e;let d=l[0]+u[0],f=l[1]+u[1],p=Math.hypot(d,f);p<1e-9?(d=l[0],f=l[1]):(d/=p,f/=p);let m=1/Math.max(d*l[0]+f*l[1],1/ld);return[e[0]+d*t*m,e[1]+f*t*m,e[2]]})}function Td(e,t){let n=new su,r=Math.max(1,Math.round(t.segments)),i=[{z:0,offset:t.startOutline,level:0}],a=0,o=t.startOutline;t.levels.forEach((e,t)=>{for(let n=1;n<=r;n+=1)i.push({z:a+e.height*n/r,offset:o+e.outline*n/r,level:t});a+=e.height,o+=e.outline});let s=$u(e.filter(e=>e.closed).map(fd)),c=[],l=[],u=[],d=[];for(let r of e){let e=r.closed?c.length:-1,a=e>=0&&s[e]?-1:1,o=i.map(e=>wd(r,e.offset*a).map(([t,n,r])=>[t,n,r+e.z])),f=o.map(e=>gd(n,e));for(let o=0;o+1<i.length;o+=1){let c=i[o],l=i[o+1],u=l.z-c.z,d=u<0||u===0&&(l.offset-c.offset)*a>0,p=pd(r,!0,t.smoothAcross?0:3*l.level);md(n,r,f[o],f[o+1],p,(e>=0&&s[e])!==d)}e>=0&&(c.push(f[0]),l.push(f.at(-1)),u.push(o[0].map(([e,t])=>[e,t])),d.push(o.at(-1).map(([e,t])=>[e,t])))}let f=a>=0;return t.capStart&&hd(n,u,c,!f),t.capEnd&&hd(n,d,l,f),n.build()}function Ed(e,t,n,r){let i=new su,a=t/2,o=Math.max(3,Math.round(n));if(!(a>0))return i.build();for(let t of e){let e=_d(t),n=e.length;if(n<2)continue;let s=e=>{let t=Math.hypot(...e);return t>1e-12?[e[0]/t,e[1]/t,e[2]/t]:[0,0,0]},c=e.map((r,i)=>{let a=t.closed?e[(i+n-1)%n]:e[Math.max(0,i-1)];return s(Sd(t.closed?e[(i+1)%n]:e[Math.min(n-1,i+1)],a))});for(let e=1;e<n;e+=1)xd(c[e],c[e])===0&&(c[e]=c[e-1]);let l=c[0],u=Math.abs(l[2])<.999?[0,0,1]:[1,0,0],d=[s(Sd(u,[l[0]*xd(u,l),l[1]*xd(u,l),l[2]*xd(u,l)]))];for(let r=0;r+1<(t.closed?n+1:n);r+=1){let t=e[r%n],i=e[(r+1)%n],a=Sd(i,t),o=xd(a,a),l=d[r],u=c[r%n],f=c[(r+1)%n];if(o<1e-24){d.push(l);continue}let p=(e,t,n)=>{let r=2/n*xd(t,e);return[e[0]-r*t[0],e[1]-r*t[1],e[2]-r*t[2]]},m=p(l,a,o),h=Sd(f,p(u,a,o)),g=xd(h,h);d.push(s(g<1e-24?m:p(m,h,g)))}if(t.closed){let e=d[n],t=d[0],r=Math.atan2(xd(bd(e,t),l),xd(e,t));for(let e=1;e<n;e+=1){let t=r*e/n,i=d[e],a=c[e],o=bd(a,i);d[e]=s([i[0]*Math.cos(t)+o[0]*Math.sin(t),i[1]*Math.cos(t)+o[1]*Math.sin(t),i[2]*Math.cos(t)+o[2]*Math.sin(t)])}}let f=e.map((e,t)=>{let n=d[t],s=bd(c[t],n);return Array.from({length:o},(t,c)=>{let l=r*cd+Math.PI*2*c/o,u=Math.cos(l)*a,d=Math.sin(l)*a;return i.vertex(e[0]+n[0]*u+s[0]*d,e[1]+n[1]*u+s[1]*d,e[2]+n[2]*u+s[2]*d)})}),p=pd(t,!0);for(let e=0;e<(t.closed?n:n-1);e+=1){let t=f[e],r=f[(e+1)%n];for(let n=0;n<o;n+=1){let a=(n+1)%o;i.face([t[n],t[a],r[a],r[n]],p[e])}}}return i.build()}function Dd(e){let t=e>>>0;return()=>{t=t+1831565813>>>0;let e=t;return e=Math.imul(e^e>>>15,e|1),e^=e+Math.imul(e^e>>>7,e|61),((e^e>>>14)>>>0)/4294967296}}var Od=e=>e*e*e*(e*(e*6-15)+10),kd=(e,t,n)=>t+e*(n-t);function Ad(e,t,n,r){let i=e&15,a=i<8?t:n,o=i<4?n:i===12||i===14?t:r;return(i&1?-a:a)+(i&2?-o:o)}function jd(e){let t=Array.from({length:256},(e,t)=>t),n=Dd(e);for(let e=255;e>0;--e){let r=Math.floor(n()*(e+1));[t[e],t[r]]=[t[r],t[e]]}let r=new Uint8Array(512);for(let e=0;e<512;e+=1)r[e]=t[e&255];return(e,t,n)=>{let i=Math.floor(e),a=Math.floor(t),o=Math.floor(n),s=i&255,c=a&255,l=o&255;e-=i,t-=a,n-=o;let u=Od(e),d=Od(t),f=Od(n),p=r[s]+c,m=r[p]+l,h=r[p+1]+l,g=r[s+1]+c,_=r[g]+l,v=r[g+1]+l;return kd(f,kd(d,kd(u,Ad(r[m],e,t,n),Ad(r[_],e-1,t,n)),kd(u,Ad(r[h],e,t-1,n),Ad(r[v],e-1,t-1,n))),kd(d,kd(u,Ad(r[m+1],e,t,n-1),Ad(r[_+1],e-1,t,n-1)),kd(u,Ad(r[h+1],e,t-1,n-1),Ad(r[v+1],e-1,t-1,n-1))))}}function Md(e,t,n){let r=jd(e),i=Array.from({length:t},(e,t)=>t===0?1:Math.max(0,n)**t),a=i.reduce((e,t)=>e+t,0);return(e,n,o)=>{let s=0;for(let a=0;a<t;a+=1){let t=2**a;s+=i[a]*r(e*t,n*t,o*t)}return s/a}}var Nd=Math.PI/180,Pd={x:[0,1,2],y:[1,2,0],z:[2,0,1]};function Fd(e,t){let[n,r,i]=Pd[eu(t,`axis`)]??Pd.z,a=Q(t,`limit`),o=mu(e),s=a?Math.min(0,Z(t,`lower`)):o.min[n],c=a?Math.max(0,Z(t,`upper`)):o.max[n];return c-s>0?{along:n,u:r,v:i,low:s,high:c,length:c-s,limited:a}:void 0}var Id=(e,t)=>e.limited?Math.min(e.high,Math.max(e.low,t)):t;function Ld(e,t,n){let r=e.positions,i=new Float32Array(r.length);for(let e=0;e<r.length;e+=3){let[a,o,s]=n(r[e+t.along],r[e+t.u],r[e+t.v]);i[e+t.along]=a,i[e+t.u]=o,i[e+t.v]=s}return{...e,positions:i}}function Rd(e,t){let n=Z(t,`angle`)*Nd,r=Fd(e,t);if(!r||Math.abs(n)<1e-9)return e;let i=n/r.length,a=1/i,o=Z(t,`direction`)*Nd,s=Math.cos(o),c=Math.sin(o);return Ld(e,r,(e,t,n)=>{let o=t*s+n*c,l=n*s-t*c,u=Id(r,e),d=e-u,f=i*u,p=Math.cos(f),m=Math.sin(f),h=a-(a-o)*p+d*m;return[(a-o)*m+d*p,h*s-l*c,h*c+l*s]})}function zd(e,t){let n=Z(t,`amount`),r=Z(t,`curve`),i=Fd(e,t);if(!i||n===0&&r===0)return e;let a=Q(t,`symmetry`);return Ld(e,i,(e,t,o)=>{let s=Id(i,e),c=a?Math.abs(s/i.length):s/i.length,l=(s-i.low)/i.length,u=1+n*c+2*r*l*(1-l);return[e,t*u,o*u]})}function Bd(e,t){let n=Z(t,`angle`)*Nd,r=Fd(e,t);if(!r||Math.abs(n)<1e-9)return e;let i=2**(Z(t,`bias`)/50);return Ld(e,r,(e,t,a)=>{let o=Id(r,e)/r.length,s=n*Math.sign(o)*Math.abs(o)**i,c=Math.cos(s),l=Math.sin(s);return[e,t*c-a*l,t*l+a*c]})}function Vd(e,t){let n=Z(t,`amount`),r=Fd(e,t);if(!r||n===0)return e;let i=Z(t,`direction`)*Nd,a=Math.cos(i)*n,o=Math.sin(i)*n;return Ld(e,r,(e,t,n)=>{let i=Id(r,e)/r.length;return[e,t+a*i,n+o*i]})}function Hd(e,t){let n=1+Z(t,`stretch`),r=Z(t,`amplify`),i=Fd(e,t);if(!i||n===1&&r===0)return e;let a=(1/Math.sqrt(Math.max(.001,Math.abs(n)))-1)*(1+r),o=(i.low+i.high)/2,s=i.length/2;return Ld(e,i,(e,t,r)=>{let c=(Id(i,e)-o)/s,l=1+a*(1-c*c);return[e*n,t*l,r*l]})}function Ud(e,t){let n=Math.min(1,Math.max(0,Z(t,`percent`)/100)),r=e.positions.length/3;if(n===0||r===0)return e;let{min:i,max:a}=mu(e),o=[0,1,2].map(e=>(i[e]+a[e])/2),s=e.positions,c=0;for(let e=0;e<s.length;e+=3)c+=Math.hypot(s[e]-o[0],s[e+1]-o[1],s[e+2]-o[2]);let l=c/r,u=new Float32Array(s.length);for(let e=0;e<s.length;e+=3){let t=s[e]-o[0],r=s[e+1]-o[1],i=s[e+2]-o[2],a=Math.hypot(t,r,i),c=a>0?(a+(l-a)*n)/a:1;u[e]=o[0]+t*c,u[e+1]=o[1]+r*c,u[e+2]=o[2]+i*c}return{...e,positions:u}}function Wd(e,t){let n=[Z(t,`strength_x`),Z(t,`strength_y`),Z(t,`strength_z`)];if(n.every(e=>e===0))return e;let r=Math.max(1e-6,Z(t,`scale`)),i=Q(t,`fractal`)?Math.max(1,Math.round(Z(t,`iterations`))):1,a=Md(Math.round(Z(t,`seed`)),i,Z(t,`roughness`)),o=e.positions,s=new Float32Array(o.length);for(let e=0;e<o.length;e+=3){let t=o[e]/r,i=o[e+1]/r,c=o[e+2]/r;for(let r=0;r<3;r+=1)s[e+r]=o[e+r]+(n[r]?n[r]*a(t+31.37*r+.37,i+17.71*r+.71,c+47.13*r+.13):0)}return{...e,positions:s}}var Gd=e=>[e>>16&255,e>>8&255,e&255],Kd=(e,t,n)=>[e[0]+(t[0]-e[0])*n,e[1]+(t[1]-e[1])*n,e[2]+(t[2]-e[2])*n],qd=e=>e-Math.floor(e),Jd=e=>e*e*e*(e*(e*6-15)+10),Yd=(e,t)=>Gd($l(e,t));function Xd(e,t,n){let r=Math.imul(e,374761393)^Math.imul(t,668265263)^Math.imul(n+1,2147483647);return r=Math.imul(r^r>>>13,1274126177),((r^r>>>16)>>>0)/4294967296}function Zd(e,t,n,r){let i=qd(e)*n,a=qd(t)*n,o=Math.floor(i),s=Math.floor(a),c=Jd(i-o),l=Jd(a-s),u=(e,t)=>Xd((e%n+n)%n,(t%n+n)%n,r),d=u(o,s)+(u(o+1,s)-u(o,s))*c;return d+(u(o,s+1)+(u(o+1,s+1)-u(o,s+1))*c-d)*l}function Qd(e,t,n,r,i,a=!1){let o=0,s=0,c=1;for(let l=0;l<r;l+=1){let r=Zd(e,t,n*2**l,i+l*1013);a&&(r=Math.abs(r*2-1)),o+=r*c,s+=c,c/=2}return o/s}function $d(e){let t=e.params;switch(e.type){case`checker`:{let e=Yd(t,`color1`),n=Yd(t,`color2`);return(t,r)=>(Math.floor(qd(t)*2)+Math.floor(qd(r)*2))%2==0?e:n}case`noise`:{let e=Yd(t,`color1`),n=Yd(t,`color2`),r=Math.max(1,Math.round(100/Z(t,`size`))),i=eu(t,`kind`),a=i===`regular`?1:Z(t,`levels`),o=Z(t,`seed`);return(t,s)=>Kd(e,n,Qd(t,s,r,a,o,i===`turbulence`))}case`gradient`:{let e=Yd(t,`color1`),n=Yd(t,`color2`),r=Yd(t,`color3`),i=Z(t,`position`)/100,a=eu(t,`shape`)===`radial`;return(t,o)=>{let s=a?Math.min(1,Math.hypot(qd(t)-.5,qd(o)-.5)*2):qd(o);return s<i?Kd(e,n,s/i):Kd(n,r,(s-i)/(1-i))}}case`bricks`:{let e=Yd(t,`brick`),n=Yd(t,`mortar`),r=Z(t,`rows`),i=Z(t,`columns`),a=Z(t,`mortar_width`)/100,o=Z(t,`variation`)/100;return(t,s)=>{let c=Math.floor(qd(s)*r),l=qd(t)*i+c%2*.5,u=Math.floor(l)%i;if(qd(qd(s)*r)<a||qd(l)<a*i/r)return n;let d=1+(Xd(u,c,7)-.5)*o;return[e[0]*d,e[1]*d,e[2]*d]}}case`marble`:{let e=Yd(t,`color1`),n=Yd(t,`color2`),r=Math.max(1,Math.round(100/Z(t,`size`))),i=1+40*(1-Z(t,`width`)/100),a=Z(t,`seed`);return(t,o)=>{let s=Math.sin((qd(t)*r+Qd(t,o,r,5,a,!0)*3)*Math.PI);return Kd(e,n,(1-Math.abs(s))**i)}}case`wood`:{let e=Yd(t,`color1`),n=Yd(t,`color2`),r=Z(t,`rings`),i=Z(t,`noise`)/100,a=Z(t,`seed`);return(t,o)=>{let s=qd((qd(t)+i*(Qd(t,o,4,4,a)-.5))*r);return Kd(e,n,(.5-.5*Math.cos(s*Math.PI*2))**1.5)}}case`bitmap`:return()=>[128,128,128]}}function ef(e,t,n,r,i){let a=i.mono??`intensity`,o=(a===`red`?e:a===`green`?t:a===`blue`?n:a===`alpha`?r:.2126*e+.7152*t+.0722*n)/255;return i.invert&&(o=1-o),i.blend&&(o=i.blend.from+(o-i.blend.from)*i.blend.amount),i.rough&&(o=Math.max(.03,1-o)),Math.min(255,Math.max(0,o*255))}function tf(e,t={}){let n=t.size??512,r=$d(e),i=t.over?Gd(t.over.color):void 0,a=t.over?.amount??1,o=new Uint8ClampedArray(n*n*4);for(let e=0;e<n;e+=1)for(let s=0;s<n;s+=1){let c=r((s+.5)/n,(e+.5)/n);if(t.levels){let e=ef(c[0],c[1],c[2],255,t.levels);c=[e,e,e]}else i&&(c=Kd(i,c,a));let l=(e*n+s)*4;o[l]=c[0],o[l+1]=c[1],o[l+2]=c[2],o[l+3]=255}return o}var nf={x:[0,1,2],y:[1,2,0],z:[2,0,1]},rf=e=>e-Math.floor(e);function af(e,t,n){let r=Z(t,`strength`);if(r===0||e.length===0)return e;let[i,a,o]=nf[eu(t,`axis`)]??nf.z,s=eu(t,`mapping`),c=[1/0,1/0,1/0],l=[-1/0,-1/0,-1/0];for(let t=0;t<e.length;t+=1)c[t%3]=Math.min(c[t%3],e[t]),l[t%3]=Math.max(l[t%3],e[t]);let u=[0,1,2].map(e=>l[e]-c[e]||1),d=[0,1,2].map(e=>(c[e]+l[e])/2),f=Z(t,`decay`)/Math.max(u[0],u[1],u[2]),p=Q(t,`luminance_center`)?Z(t,`center`):0,m=n&&n.type!==`bitmap`?$d(n):void 0,h=n?Z(n.params,`u_tile`):1,g=n?Z(n.params,`v_tile`):1,_=new Float32Array(e.length),v=[0,0,0];for(let t=0;t<e.length;t+=3){let n=e[t+i]-d[i],c=e[t+a]-d[a],l=e[t+o]-d[o],y=Math.hypot(c,l),b=Math.hypot(n,c,l),x=Math.atan2(l,c)/(2*Math.PI)+.5,S,C;if(v.fill(0),s===`planar`)x=c/u[a]+.5,S=l/u[o]+.5,v[i]=1,C=Math.abs(n);else if(s===`cylindrical`)S=n/u[i]+.5,y>0&&(v[a]=c/y,v[o]=l/y),C=y;else{let e=b>0?Math.acos(n/b)/Math.PI:.5;if(S=1-e,s===`shrink_wrap`){let t=Math.atan2(l,c);x=.5+e*Math.cos(t)/2,S=.5+e*Math.sin(t)/2}b>0&&(v[i]=n/b,v[a]=c/b,v[o]=l/b),C=b}let w=m?.(rf(x*h),rf(S*g)),T=r*((w?(w[0]*.3+w[1]*.59+w[2]*.11)/255:1)-p)*Math.exp(-f*C);for(let n=0;n<3;n+=1)_[t+n]=e[t+n]+v[n]*T}return _}function of(e){let t=[1/0,1/0,1/0],n=[-1/0,-1/0,-1/0];for(let r=0;r<e.length;r+=1){let i=r%3;t[i]=Math.min(t[i],e[r]),n[i]=Math.max(n[i],e[r])}if(e.length===0)return{min:[0,0,0],size:[1,1,1]};let r=Math.max(n[0]-t[0],n[1]-t[1],n[2]-t[2])||1,i=[0,1,2].map(e=>Math.max(n[e]-t[e],r/100));return{min:[0,1,2].map(e=>(t[e]+n[e]-i[e])/2),size:i}}var sf=[[1,1],[1,2,1],[1,3,3,1]];function cf(e,t,n){let r=sf[e-2];for(let i=0;i<e;i+=1)n[i]=r[i]*t**i*(1-t)**(e-1-i);return n}function lf(e,t,n){if(!n||e.length===0)return e;let{min:r,size:i}=of(e),a=new Float32Array(e.length),o=[],s=[],c=[];for(let l=0;l<e.length;l+=3){cf(t,(e[l]-r[0])/i[0],o),cf(t,(e[l+1]-r[1])/i[1],s),cf(t,(e[l+2]-r[2])/i[2],c);let u=0,d=0,f=0;for(let e=0,r=0;e<t;e+=1)for(let i=0;i<t;i+=1)for(let a=0;a<t;a+=1,r+=3){let t=o[a]*s[i]*c[e];u+=t*n[r],d+=t*n[r+1],f+=t*n[r+2]}a[l]=e[l]+u*i[0],a[l+1]=e[l+1]+d*i[1],a[l+2]=e[l+2]+f*i[2]}return a}var uf=1e6;function df(e,t,n,r=uf){let i=e,a=0;for(;a<t&&i.faceVertices.length>0&&i.faceVertices.length<=r;)i=ff(i,n),a+=1;return{mesh:i,applied:a}}function ff(e,t){let n=lu(e),r=cu(e),{positions:i,faceStarts:a,faceVertices:o}=e,s=(e,t)=>e+1===a[t+1]?a[t]:e+1,c=new Map,l=[],u=[],d=new Uint32Array(o.length);for(let e=0;e<r;e+=1)for(let t=a[e];t<a[e+1];t+=1){let r=o[t],i=o[s(t,e)],a=Math.min(r,i)*n+Math.max(r,i),f=c.get(a);f===void 0?(f=l.length/2,c.set(a,f),l.push(r,i),u.push(e,-1,0)):u[f*3+1]===-1&&(u[f*3+1]=e),u[f*3+2]+=1,d[t]=f}let f=l.length/2,p=new Float64Array(r*3);for(let e=0;e<r;e+=1){let t=a[e+1]-a[e];for(let n=a[e];n<a[e+1];n+=1)for(let r=0;r<3;r+=1)p[e*3+r]+=i[o[n]*3+r]/t}let m=e=>u[e*3+2]!==2,h=new Float64Array(f*3);for(let e=0;e<f;e+=1){let t=l[e*2],n=l[e*2+1];for(let r=0;r<3;r+=1){let a=(i[t*3+r]+i[n*3+r])/2;h[e*3+r]=m(e)?a:(a+(p[u[e*3]*3+r]+p[u[e*3+1]*3+r])/2)/2}}let g=new Float64Array(n*3),_=new Uint32Array(n),v=new Float64Array(n*3),y=new Uint32Array(n),b=new Float64Array(n*3),x=new Uint32Array(n);for(let e=0;e<r;e+=1)for(let t=a[e];t<a[e+1];t+=1){let n=o[t];_[n]+=1;for(let t=0;t<3;t+=1)g[n*3+t]+=p[e*3+t]}for(let e=0;e<f;e+=1){let t=l[e*2],n=l[e*2+1];for(let[r,a]of[[t,n],[n,t]]){y[r]+=1;for(let e=0;e<3;e+=1)v[r*3+e]+=(i[r*3+e]+i[a*3+e])/2;if(m(e)){x[r]+=1;for(let e=0;e<3;e+=1)b[r*3+e]+=i[a*3+e]}}}let S=new Float32Array((n+f+r)*3);for(let e=0;e<n;e+=1){let t=y[e];for(let n=0;n<3;n+=1){let r=i[e*3+n],a=r;x[e]===2&&_[e]>1?a=.75*r+.125*b[e*3+n]:x[e]===0&&t>=3&&_[e]>0&&(a=(g[e*3+n]/_[e]+2*v[e*3+n]/t+(t-3)*r)/t),S[e*3+n]=a}}S.set(h,n*3),S.set(p,(n+f)*3);let C=new Uint32Array(o.length+1),w=new Uint32Array(o.length*4),T=new Uint32Array(o.length),E=e.materialIds?new Uint32Array(o.length):void 0,D=0;for(let i=0;i<r;i+=1){let r=a[i],s=a[i+1];for(let a=r;a<s;a+=1){let c=a===r?s-1:a-1;w.set([o[a],n+d[a],n+f+i,n+d[c]],D*4),T[D]=t?1:e.smoothing[i],E&&(E[D]=e.materialIds[i]),D+=1,C[D]=D*4}}return{positions:S,faceStarts:C,faceVertices:w,smoothing:T,...E?{materialIds:E}:{}}}var pf=[`bend`,`taper`,`twist`,`noise`,`skew`,`stretch`,`spherify`,`ffd2`,`ffd3`,`ffd4`,`displace`,`morph`,`meshsmooth`,`uvwmap`,`unwrap`,`material`,`extrude`,`lathe`,`bevel`],mf=e=>ql(`axis`,e,[[`x`,`X`],[`y`,`Y`],[`z`,`Z`]],`z`),hf=[Y(`limit`,`Limit Effect`,!1),q(`upper`,`Upper Limit`,0),q(`lower`,`Lower Limit`,0,!0)];function gf(e){let t=[];for(let n of e.splines)for(let e of n.knots)t.push(...e.point),(e.type===`bezier`||e.type===`bezier_corner`)&&t.push(...e.point.map((t,n)=>t+e.in[n]),...e.point.map((t,n)=>t+e.out[n]));return new Float32Array(t)}function _f(e){return{apply:(t,n,r)=>({mesh:e(t,n,r)}),shape:({shape:t},n,r)=>{let i=e({positions:gf(t),faceStarts:new Uint32Array(1),faceVertices:new Uint32Array,smoothing:new Uint32Array},n,r).positions,a=0,o=()=>{let e=[i[a],i[a+1],i[a+2]];return a+=3,e},s=e=>{let t=o();return[t[0]-e[0],t[1]-e[1],t[2]-e[2]]};return{shape:{splines:t.splines.map(e=>({closed:e.closed,knots:e.knots.map(e=>{let t=o();return e.type===`bezier`||e.type===`bezier_corner`?Fu(e.type,t,s(t),s(t)):Fu(e.type,t)})}))}}}}}var vf=e=>({shapesOnly:!0,apply:t=>({mesh:t,note:`${e} works on shapes; below it the object is a mesh already, so it changes nothing.`})}),yf=[Y(`cap_start`,`Cap Start`,!0),Y(`cap_end`,`Cap End`,!0)],bf=e=>_f((t,n,r)=>{let i=e(t.positions,n,r);return i===t.positions?t:{...t,positions:i}}),xf={ffd2:2,ffd3:3,ffd4:4},Sf=e=>({label:`FFD ${e}x${e}x${e}`,params:[],...bf((t,n,r)=>lf(t,e,r?.lattice))}),Cf={bend:{label:`Bend`,..._f(Rd),params:[Kl(`angle`,`Angle`,0),Kl(`direction`,`Direction`,0),mf(`Bend Axis`),...hf]},taper:{label:`Taper`,..._f(zd),params:[X(`amount`,`Amount`,0,-10,10),X(`curve`,`Curve`,0,-10,10),mf(`Primary Axis`),Y(`symmetry`,`Symmetry`,!1),...hf]},twist:{label:`Twist`,..._f(Bd),params:[Kl(`angle`,`Angle`,0),X(`bias`,`Bias`,0,-100,100),mf(`Twist Axis`),...hf]},noise:{label:`Noise`,..._f(Wd),params:[J(`seed`,`Seed`,0,0,99999),q(`scale`,`Scale`,100),Y(`fractal`,`Fractal`,!1),X(`roughness`,`Roughness`,0,0,1),J(`iterations`,`Iterations`,6,1,10),q(`strength_x`,`Strength X`,0,!0),q(`strength_y`,`Strength Y`,0,!0),q(`strength_z`,`Strength Z`,0,!0)]},skew:{label:`Skew`,..._f(Vd),params:[q(`amount`,`Amount`,0,!0),Kl(`direction`,`Direction`,0),mf(`Skew Axis`),...hf]},stretch:{label:`Stretch`,..._f(Hd),params:[X(`stretch`,`Stretch`,0,-10,10),X(`amplify`,`Amplify`,0,-10,10),mf(`Stretch Axis`),...hf]},spherify:{label:`Spherify`,..._f(Ud),params:[X(`percent`,`Percent`,100,0,100)]},ffd2:Sf(2),ffd3:Sf(3),ffd4:Sf(4),displace:{label:`Displace`,...bf((e,t,n)=>af(e,t,n?.map)),params:[q(`strength`,`Strength`,0,!0),X(`decay`,`Decay`,0,0,10),Y(`luminance_center`,`Luminance Center`,!1),X(`center`,`Center`,.5,0,1),ql(`mapping`,`Mapping`,[[`planar`,`Planar`],[`cylindrical`,`Cylindrical`],[`spherical`,`Spherical`],[`shrink_wrap`,`Shrink Wrap`]],`planar`),mf(`Alignment`)]},morph:{label:`Morph`,params:nu,apply:e=>({mesh:e})},meshsmooth:{label:`MeshSmooth`,params:[J(`iterations`,`Iterations`,1,0,4),Y(`smooth`,`Smooth Result`,!0)],apply:(e,t)=>{let n=Z(t,`iterations`),r=df(e,n,Q(t,`smooth`));return r.applied<n?{mesh:r.mesh,note:`Smoothed ${r.applied} of ${n} times; more would pass ${uf.toLocaleString(`en-US`)} faces.`}:{mesh:r.mesh}}},uvwmap:{label:`UVW Map`,params:[ql(`mapping`,`Mapping`,[[`planar`,`Planar`],[`cylindrical`,`Cylindrical`],[`spherical`,`Spherical`],[`box`,`Box`]],`planar`),Y(`cap`,`Cap (cylindrical)`,!0),mf(`Alignment`),X(`u_tile`,`U Tile`,1,.001,1e4),X(`v_tile`,`V Tile`,1,.001,1e4)],apply:(e,t)=>({mesh:xu(e,{type:eu(t,`mapping`),axis:{x:0,y:1,z:2}[eu(t,`axis`)],uTile:Z(t,`u_tile`),vTile:Z(t,`v_tile`),caps:Q(t,`cap`)})})},unwrap:{label:`Unwrap UVW`,params:[],apply:e=>({mesh:e})},material:{label:`Material`,params:[J(`material_id`,`Material ID`,1,1,ou)],apply:(e,t)=>({mesh:{...e,materialIds:new Uint32Array(cu(e)).fill(Z(t,`material_id`))}})},extrude:{label:`Extrude`,...vf(`Extrude`),params:[q(`amount`,`Amount`,0,!0),J(`segments`,`Segments`,1,1,1e3),...yf,Y(`smooth`,`Smooth`,!0)],shape:({lines:e},t)=>({mesh:yd(e,{amount:Z(t,`amount`),segments:Z(t,`segments`),capStart:Q(t,`cap_start`),capEnd:Q(t,`cap_end`),smooth:Q(t,`smooth`)})})},lathe:{label:`Lathe`,...vf(`Lathe`),params:[{...Kl(`degrees`,`Degrees`,360),min:-360,max:360},Y(`weld_core`,`Weld Core`,!1),Y(`flip`,`Flip Normals`,!1),J(`segments`,`Segments`,16,3,1e3),...yf,ql(`direction`,`Direction`,[[`x`,`X`],[`y`,`Y`],[`z`,`Z`]],`y`),ql(`align`,`Align`,[[`min`,`Min`],[`center`,`Center`],[`max`,`Max`]],`center`),Y(`smooth`,`Smooth`,!0)],shape:({lines:e},t)=>({mesh:Cd(e,{degrees:Z(t,`degrees`),segments:Z(t,`segments`),axis:eu(t,`direction`),align:eu(t,`align`),weldCore:Q(t,`weld_core`),flip:Q(t,`flip`),capStart:Q(t,`cap_start`),capEnd:Q(t,`cap_end`),smooth:Q(t,`smooth`)})})},bevel:{label:`Bevel`,...vf(`Bevel`),params:[q(`start_outline`,`Start Outline`,0,!0),q(`height1`,`Level 1 Height`,0,!0),q(`outline1`,`Level 1 Outline`,0,!0),Y(`level2`,`Level 2`,!1),q(`height2`,`Level 2 Height`,0,!0),q(`outline2`,`Level 2 Outline`,0,!0),Y(`level3`,`Level 3`,!1),q(`height3`,`Level 3 Height`,0,!0),q(`outline3`,`Level 3 Outline`,0,!0),J(`segments`,`Segments`,1,1,100),Y(`smooth_across`,`Smooth Across Levels`,!1),...yf],shape:({lines:e},t)=>({mesh:Td(e,{startOutline:Z(t,`start_outline`),segments:Z(t,`segments`),smoothAcross:Q(t,`smooth_across`),capStart:Q(t,`cap_start`),capEnd:Q(t,`cap_end`),levels:[1,2,3].filter(e=>e===1||Q(t,`level${e}`)).map(e=>({height:Z(t,`height${e}`),outline:Z(t,`outline${e}`)}))})})}};function wf(e){return typeof e==`string`&&pf.includes(e)}function Tf(e){let t=Math.abs(Z(e,`width`)),n=Math.abs(Z(e,`length`)),r=Z(e,`height`),i=Z(e,`width_segments`),a=Z(e,`length_segments`),o=Z(e,`height_segments`),s=new su,c=new Map,l=(e,l,u)=>{let d=e+(i+1)*(l+(a+1)*u),f=c.get(d);return f===void 0&&(f=s.vertex(-t/2+t*e/i,-n/2+n*l/a,Math.abs(r)*u/o),c.set(d,f)),f};for(let e=0;e<i;e+=1){for(let t=0;t<a;t+=1)s.face([l(e,t,0),l(e,t+1,0),l(e+1,t+1,0),l(e+1,t,0)],1,1),s.face([l(e,t,o),l(e+1,t,o),l(e+1,t+1,o),l(e,t+1,o)],2,2);for(let t=0;t<o;t+=1)s.face([l(e,0,t),l(e+1,0,t),l(e+1,0,t+1),l(e,0,t+1)],4,3),s.face([l(e,a,t),l(e,a,t+1),l(e+1,a,t+1),l(e+1,a,t)],8,5)}for(let e=0;e<a;e+=1)for(let t=0;t<o;t+=1)s.face([l(0,e,t),l(0,e,t+1),l(0,e+1,t+1),l(0,e+1,t)],16,6),s.face([l(i,e,t),l(i,e+1,t),l(i,e+1,t+1),l(i,e,t+1)],32,4);let u=s.build();return r<0?hu(u):u}function Ef(e){let t=Math.abs(Z(e,`width`)),n=Math.abs(Z(e,`length`)),r=Z(e,`width_segments`),i=Z(e,`length_segments`),a=new su,o=e=>Array.from({length:r+1},(o,s)=>a.vertex(-t/2+t*s/r,-n/2+n*e/i,0)),s=Array.from({length:i+1},(e,t)=>o(t));for(let e=0;e<i;e+=1)for(let t=0;t<r;t+=1)a.face([s[e][t],s[e][t+1],s[e+1][t+1],s[e+1][t]],1);return a.build()}function Df(e){let t=Math.abs(Z(e,`width`)),n=Math.abs(Z(e,`depth`)),r=Z(e,`height`),i=new su,a=[[-t/2,-n/2],[t/2,-n/2],[t/2,n/2],[-t/2,n/2]].map(([e,t])=>i.vertex(e,t,0)),o=i.vertex(0,0,Math.abs(r)),[s,c,l,u]=a;i.face([s,u,l,c],1),i.face([s,c,o],2),i.face([c,l,o],4),i.face([l,u,o],8),i.face([u,s,o],16);let d=i.build();return r<0?hu(d):d}var Of=Math.PI*2;function kf(e){let t=Math.abs(Z(e,`radius`)),n=Z(e,`segments`),r=+!!Q(e,`smooth`),i=Math.max(2,Math.floor(n/2)),a=new su,o=a.vertex(0,0,t),s=[];for(let e=1;e<i;e+=1){let r=Math.PI*e/i;s.push(Array.from({length:n},(e,i)=>{let o=Of*i/n;return a.vertex(t*Math.sin(r)*Math.cos(o),t*Math.sin(r)*Math.sin(o),t*Math.cos(r))}))}let c=a.vertex(0,0,-t);for(let e=0;e<n;e+=1){let t=(e+1)%n;a.face([o,s[0][e],s[0][t]],r);for(let n=0;n+1<s.length;n+=1)a.face([s[n][e],s[n+1][e],s[n+1][t],s[n][t]],r);a.face([s[s.length-1][e],c,s[s.length-1][t]],r)}return a.build()}function Af(e){let t=Math.abs(Z(e,`radius`)),n=Z(e,`segments`),r=+!!Q(e,`smooth`),i=(1+Math.sqrt(5))/2,a=Math.atan(1/i),o=[[-1,i,0],[1,i,0],[-1,-i,0],[1,-i,0],[0,-1,i],[0,1,i],[0,-1,-i],[0,1,-i],[i,0,-1],[i,0,1],[-i,0,-1],[-i,0,1]].map(([e,t,n])=>[e,t*Math.cos(a)-n*Math.sin(a),t*Math.sin(a)+n*Math.cos(a)]),s=[[0,11,5],[0,5,1],[0,1,7],[0,7,10],[0,10,11],[1,5,9],[5,11,4],[11,10,2],[10,7,6],[7,1,8],[3,9,4],[3,4,2],[3,2,6],[3,6,8],[3,8,9],[4,9,5],[2,4,11],[6,2,10],[8,6,7],[9,8,1]],c=new su,l=new Map,u=(e,r,i,a,o)=>{let s=e[0]+(r[0]-e[0])*a/n+(i[0]-e[0])*o/n,u=e[1]+(r[1]-e[1])*a/n+(i[1]-e[1])*o/n,d=e[2]+(r[2]-e[2])*a/n+(i[2]-e[2])*o/n,f=Math.hypot(s,u,d),p=`${Math.round(s/f*1e7)},${Math.round(u/f*1e7)},${Math.round(d/f*1e7)}`,m=l.get(p);return m===void 0&&(m=c.vertex(t*s/f,t*u/f,t*d/f),l.set(p,m)),m};for(let[e,t,i]of s){let a=o[e],s=o[t],l=o[i];for(let e=0;e<n;e+=1)for(let t=0;t<n-e;t+=1)c.face([u(a,s,l,e,t),u(a,s,l,e+1,t),u(a,s,l,e,t+1)],r),e+t<n-1&&c.face([u(a,s,l,e+1,t),u(a,s,l,e+1,t+1),u(a,s,l,e,t+1)],r)}return c.build()}function jf(e,t,n,r){if(t===0){let t=e.vertex(0,0,n);return Array.from({length:r},()=>t)}return Array.from({length:r},(i,a)=>e.vertex(t*Math.cos(Of*a/r),t*Math.sin(Of*a/r),n))}function Mf(e,t,n,r,i,a,o){if(n===0)return;let s=t.length;if(i<=1){e.face(a?t:[...t].reverse(),o);return}let c=t;for(let t=i-1;t>=0;--t){let l=t===0?jf(e,0,r,s):jf(e,n*t/i,r,s);for(let t=0;t<s;t+=1){let n=(t+1)%s;e.face(a?[c[t],c[n],l[n],l[t]]:[c[t],l[t],l[n],c[n]],o)}c=l}}function Nf(e){let t=new su,n=Math.abs(e.height),r=Array.from({length:e.heightSegments+1},(r,i)=>jf(t,e.bottom+(e.top-e.bottom)*i/e.heightSegments,n*i/e.heightSegments,e.sides));for(let n=0;n<e.heightSegments;n+=1)for(let i=0;i<e.sides;i+=1){let a=(i+1)%e.sides;t.face([r[n][i],r[n][a],r[n+1][a],r[n+1][i]],+!!e.smooth)}Mf(t,r[e.heightSegments],e.top,n,e.capSegments,!0,2),Mf(t,r[0],e.bottom,0,e.capSegments,!1,4);let i=t.build();return e.height<0?hu(i):i}var Pf=e=>({height:Z(e,`height`),heightSegments:Z(e,`height_segments`),capSegments:Z(e,`cap_segments`),sides:Z(e,`sides`),smooth:Q(e,`smooth`)});function Ff(e){let t=Math.abs(Z(e,`radius`));return Nf({...Pf(e),bottom:t,top:t})}function If(e){return Nf({...Pf(e),bottom:Math.abs(Z(e,`radius1`)),top:Math.abs(Z(e,`radius2`))})}function Lf(e){let{height:t,heightSegments:n,capSegments:r,sides:i,smooth:a}=Pf(e),o=Math.abs(Z(e,`radius1`)),s=Math.abs(Z(e,`radius2`)),c=Math.max(o,s),l=Math.min(o,s),u=Math.abs(t),d=new su,f=e=>u*e/n,p=Array.from({length:n+1},(e,t)=>jf(d,c,f(t),i)),m=Array.from({length:n+1},(e,t)=>jf(d,l,f(t),i));for(let e=0;e<n;e+=1)for(let t=0;t<i;t+=1){let n=(t+1)%i;d.face([p[e][t],p[e][n],p[e+1][n],p[e+1][t]],+!!a),d.face([m[e][t],m[e+1][t],m[e+1][n],m[e][n]],a?2:0)}for(let[e,t,a]of[[n,!0,4],[0,!1,8]]){let n=p[e];for(let o=r-1;o>=0;--o){let s=o===0?m[e]:jf(d,l+(c-l)*o/r,f(e),i);for(let e=0;e<i;e+=1){let r=(e+1)%i;d.face(t?[n[e],n[r],s[r],s[e]]:[n[e],s[e],s[r],n[r]],a)}n=s}}let h=d.build();return t<0?hu(h):h}function Rf(e){let t=Math.abs(Z(e,`radius1`)),n=Math.abs(Z(e,`radius2`)),r=Z(e,`segments`),i=Z(e,`sides`),a=+!!Q(e,`smooth`),o=new su,s=Array.from({length:r},(e,a)=>Array.from({length:i},(e,s)=>{let c=Of*a/r,l=Of*s/i;return o.vertex((t+n*Math.cos(l))*Math.cos(c),(t+n*Math.cos(l))*Math.sin(c),n*Math.sin(l))}));for(let e=0;e<r;e+=1)for(let t=0;t<i;t+=1){let n=(e+1)%r,c=(t+1)%i;o.face([s[e][t],s[n][t],s[n][c],s[e][c]],a)}return o.build()}var zf=class extends Cr{constructor(e=50,t=10,n=!0,r=!0,i=!0,a=!0,o=!0){let s=[0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,3,16,17,18,7,19,20,21,11,22,23,24,15,25,26,27,18,28,29,30,21,31,32,33,24,34,35,36,27,37,38,39,30,40,41,0,33,42,43,4,36,44,45,8,39,46,47,12,12,13,14,15,48,49,50,51,52,53,54,55,56,57,58,59,15,25,26,27,51,60,61,62,55,63,64,65,59,66,67,68,27,37,38,39,62,69,70,71,65,72,73,74,68,75,76,77,39,46,47,12,71,78,79,48,74,80,81,52,77,82,83,56,56,57,58,59,84,85,86,87,88,89,90,91,92,93,94,95,59,66,67,68,87,96,97,98,91,99,100,101,95,102,103,104,68,75,76,77,98,105,106,107,101,108,109,110,104,111,112,113,77,82,83,56,107,114,115,84,110,116,117,88,113,118,119,92,120,121,122,123,124,125,126,127,128,129,130,131,132,133,134,135,123,136,137,120,127,138,139,124,131,140,141,128,135,142,143,132,132,133,134,135,144,145,146,147,148,149,150,151,68,152,153,154,135,142,143,132,147,155,156,144,151,157,158,148,154,159,160,68,161,162,163,164,165,166,167,168,169,170,171,172,173,174,175,176,164,177,178,161,168,179,180,165,172,181,182,169,176,183,184,173,173,174,175,176,185,186,187,188,189,190,191,192,193,194,195,196,176,183,184,173,188,197,198,185,192,199,200,189,196,201,202,193,203,203,203,203,204,205,206,207,208,208,208,208,209,210,211,212,203,203,203,203,207,213,214,215,208,208,208,208,212,216,217,218,203,203,203,203,215,219,220,221,208,208,208,208,218,222,223,224,203,203,203,203,221,225,226,204,208,208,208,208,224,227,228,209,209,210,211,212,229,230,231,232,233,234,235,236,237,238,239,240,212,216,217,218,232,241,242,243,236,244,245,246,240,247,248,249,218,222,223,224,243,250,251,252,246,253,254,255,249,256,257,258,224,227,228,209,252,259,260,229,255,261,262,233,258,263,264,237,265,265,265,265,266,267,268,269,270,271,272,273,92,119,118,113,265,265,265,265,269,274,275,276,273,277,278,279,113,112,111,104,265,265,265,265,276,280,281,282,279,283,284,285,104,103,102,95,265,265,265,265,282,286,287,266,285,288,289,270,95,94,93,92],c=[1.4,0,2.4,1.4,-.784,2.4,.784,-1.4,2.4,0,-1.4,2.4,1.3375,0,2.53125,1.3375,-.749,2.53125,.749,-1.3375,2.53125,0,-1.3375,2.53125,1.4375,0,2.53125,1.4375,-.805,2.53125,.805,-1.4375,2.53125,0,-1.4375,2.53125,1.5,0,2.4,1.5,-.84,2.4,.84,-1.5,2.4,0,-1.5,2.4,-.784,-1.4,2.4,-1.4,-.784,2.4,-1.4,0,2.4,-.749,-1.3375,2.53125,-1.3375,-.749,2.53125,-1.3375,0,2.53125,-.805,-1.4375,2.53125,-1.4375,-.805,2.53125,-1.4375,0,2.53125,-.84,-1.5,2.4,-1.5,-.84,2.4,-1.5,0,2.4,-1.4,.784,2.4,-.784,1.4,2.4,0,1.4,2.4,-1.3375,.749,2.53125,-.749,1.3375,2.53125,0,1.3375,2.53125,-1.4375,.805,2.53125,-.805,1.4375,2.53125,0,1.4375,2.53125,-1.5,.84,2.4,-.84,1.5,2.4,0,1.5,2.4,.784,1.4,2.4,1.4,.784,2.4,.749,1.3375,2.53125,1.3375,.749,2.53125,.805,1.4375,2.53125,1.4375,.805,2.53125,.84,1.5,2.4,1.5,.84,2.4,1.75,0,1.875,1.75,-.98,1.875,.98,-1.75,1.875,0,-1.75,1.875,2,0,1.35,2,-1.12,1.35,1.12,-2,1.35,0,-2,1.35,2,0,.9,2,-1.12,.9,1.12,-2,.9,0,-2,.9,-.98,-1.75,1.875,-1.75,-.98,1.875,-1.75,0,1.875,-1.12,-2,1.35,-2,-1.12,1.35,-2,0,1.35,-1.12,-2,.9,-2,-1.12,.9,-2,0,.9,-1.75,.98,1.875,-.98,1.75,1.875,0,1.75,1.875,-2,1.12,1.35,-1.12,2,1.35,0,2,1.35,-2,1.12,.9,-1.12,2,.9,0,2,.9,.98,1.75,1.875,1.75,.98,1.875,1.12,2,1.35,2,1.12,1.35,1.12,2,.9,2,1.12,.9,2,0,.45,2,-1.12,.45,1.12,-2,.45,0,-2,.45,1.5,0,.225,1.5,-.84,.225,.84,-1.5,.225,0,-1.5,.225,1.5,0,.15,1.5,-.84,.15,.84,-1.5,.15,0,-1.5,.15,-1.12,-2,.45,-2,-1.12,.45,-2,0,.45,-.84,-1.5,.225,-1.5,-.84,.225,-1.5,0,.225,-.84,-1.5,.15,-1.5,-.84,.15,-1.5,0,.15,-2,1.12,.45,-1.12,2,.45,0,2,.45,-1.5,.84,.225,-.84,1.5,.225,0,1.5,.225,-1.5,.84,.15,-.84,1.5,.15,0,1.5,.15,1.12,2,.45,2,1.12,.45,.84,1.5,.225,1.5,.84,.225,.84,1.5,.15,1.5,.84,.15,-1.6,0,2.025,-1.6,-.3,2.025,-1.5,-.3,2.25,-1.5,0,2.25,-2.3,0,2.025,-2.3,-.3,2.025,-2.5,-.3,2.25,-2.5,0,2.25,-2.7,0,2.025,-2.7,-.3,2.025,-3,-.3,2.25,-3,0,2.25,-2.7,0,1.8,-2.7,-.3,1.8,-3,-.3,1.8,-3,0,1.8,-1.5,.3,2.25,-1.6,.3,2.025,-2.5,.3,2.25,-2.3,.3,2.025,-3,.3,2.25,-2.7,.3,2.025,-3,.3,1.8,-2.7,.3,1.8,-2.7,0,1.575,-2.7,-.3,1.575,-3,-.3,1.35,-3,0,1.35,-2.5,0,1.125,-2.5,-.3,1.125,-2.65,-.3,.9375,-2.65,0,.9375,-2,-.3,.9,-1.9,-.3,.6,-1.9,0,.6,-3,.3,1.35,-2.7,.3,1.575,-2.65,.3,.9375,-2.5,.3,1.125,-1.9,.3,.6,-2,.3,.9,1.7,0,1.425,1.7,-.66,1.425,1.7,-.66,.6,1.7,0,.6,2.6,0,1.425,2.6,-.66,1.425,3.1,-.66,.825,3.1,0,.825,2.3,0,2.1,2.3,-.25,2.1,2.4,-.25,2.025,2.4,0,2.025,2.7,0,2.4,2.7,-.25,2.4,3.3,-.25,2.4,3.3,0,2.4,1.7,.66,.6,1.7,.66,1.425,3.1,.66,.825,2.6,.66,1.425,2.4,.25,2.025,2.3,.25,2.1,3.3,.25,2.4,2.7,.25,2.4,2.8,0,2.475,2.8,-.25,2.475,3.525,-.25,2.49375,3.525,0,2.49375,2.9,0,2.475,2.9,-.15,2.475,3.45,-.15,2.5125,3.45,0,2.5125,2.8,0,2.4,2.8,-.15,2.4,3.2,-.15,2.4,3.2,0,2.4,3.525,.25,2.49375,2.8,.25,2.475,3.45,.15,2.5125,2.9,.15,2.475,3.2,.15,2.4,2.8,.15,2.4,0,0,3.15,.8,0,3.15,.8,-.45,3.15,.45,-.8,3.15,0,-.8,3.15,0,0,2.85,.2,0,2.7,.2,-.112,2.7,.112,-.2,2.7,0,-.2,2.7,-.45,-.8,3.15,-.8,-.45,3.15,-.8,0,3.15,-.112,-.2,2.7,-.2,-.112,2.7,-.2,0,2.7,-.8,.45,3.15,-.45,.8,3.15,0,.8,3.15,-.2,.112,2.7,-.112,.2,2.7,0,.2,2.7,.45,.8,3.15,.8,.45,3.15,.112,.2,2.7,.2,.112,2.7,.4,0,2.55,.4,-.224,2.55,.224,-.4,2.55,0,-.4,2.55,1.3,0,2.55,1.3,-.728,2.55,.728,-1.3,2.55,0,-1.3,2.55,1.3,0,2.4,1.3,-.728,2.4,.728,-1.3,2.4,0,-1.3,2.4,-.224,-.4,2.55,-.4,-.224,2.55,-.4,0,2.55,-.728,-1.3,2.55,-1.3,-.728,2.55,-1.3,0,2.55,-.728,-1.3,2.4,-1.3,-.728,2.4,-1.3,0,2.4,-.4,.224,2.55,-.224,.4,2.55,0,.4,2.55,-1.3,.728,2.55,-.728,1.3,2.55,0,1.3,2.55,-1.3,.728,2.4,-.728,1.3,2.4,0,1.3,2.4,.224,.4,2.55,.4,.224,2.55,.728,1.3,2.55,1.3,.728,2.55,.728,1.3,2.4,1.3,.728,2.4,0,0,0,1.425,0,0,1.425,.798,0,.798,1.425,0,0,1.425,0,1.5,0,.075,1.5,.84,.075,.84,1.5,.075,0,1.5,.075,-.798,1.425,0,-1.425,.798,0,-1.425,0,0,-.84,1.5,.075,-1.5,.84,.075,-1.5,0,.075,-1.425,-.798,0,-.798,-1.425,0,0,-1.425,0,-1.5,-.84,.075,-.84,-1.5,.075,0,-1.5,.075,.798,-1.425,0,1.425,-.798,0,.84,-1.5,.075,1.5,-.84,.075];super(),t=Math.max(2,Math.floor(t));let l=1.3,u=3.15*(o?1:l)/2,d=e/u,f=n?(8*t-4)*t:0;f+=r?(16*t-4)*t:0,f+=i?40*t*t:0;let p=new Uint32Array(f*3),m=n?4:0;m+=r?8:0,m+=i?20:0,m*=(t+1)*(t+1);let h=new Float32Array(m*3),g=new Float32Array(m*3),_=new Float32Array(m*2),v=new U;v.set(-1,3,-3,1,3,-6,3,0,-3,3,0,0,1,0,0,0);let y=[],b=[],x=[],S=[],C=[],w=[],T=[],E=[],D=[],O=new V,k,A,ee,te,j=0,M=0,ne=new V,re=new U,ie=new U,ae=new Ft,oe=new Ft,se=new Ft,ce=new Ft,le=new V,ue=new V,N=v.clone();N.transpose();let de=(e,t,n)=>!(h[e*3]===h[t*3]&&h[e*3+1]===h[t*3+1]&&h[e*3+2]===h[t*3+2]||h[e*3]===h[n*3]&&h[e*3+1]===h[n*3+1]&&h[e*3+2]===h[n*3+2]||h[t*3]===h[n*3]&&h[t*3+1]===h[n*3+1]&&h[t*3+2]===h[n*3+2]);for(let e=0;e<3;e++)w[e]=new U;let fe=i?0:20,pe=n?32:28,me=t+1,he=0,ge=0,_e=0,ve=0,ye=0;for(let e=fe;e<pe;e++)if(r||e<20||e>=28){for(let t=0;t<3;t++){for(let n=0;n<4;n++)for(let r=0;r<4;r++)y[r*4+n]=c[s[e*16+n*4+r]*3+t],a&&e>=20&&e<28&&t!==2&&(y[r*4+n]*=1.077),!o&&t===2&&(y[r*4+n]*=l);re.set(y[0],y[1],y[2],y[3],y[4],y[5],y[6],y[7],y[8],y[9],y[10],y[11],y[12],y[13],y[14],y[15]),ie.multiplyMatrices(re,v),w[t].multiplyMatrices(N,ie)}for(let e=0;e<=t;e++){let n=e/t;for(let e=0;e<=t;e++){let r=e/t;for(te=4,A=ee=1;te--;)b[te]=A,x[te]=ee,A*=n,ee*=r,te===3?(S[te]=C[te]=0,j=M=1):(S[te]=j*(3-te),C[te]=M*(3-te),j*=n,M*=r);ae.fromArray(b),oe.fromArray(x),se.fromArray(S),ce.fromArray(C);for(let e=0;e<3;e++)k=ae.clone(),k.applyMatrix4(w[e]),T[e]=k.dot(oe),k=se.clone(),k.applyMatrix4(w[e]),E[e]=k.dot(oe),k=ae.clone(),k.applyMatrix4(w[e]),D[e]=k.dot(ce);le.fromArray(E),ue.fromArray(D),O.crossVectors(ue,le),O.normalize(),T[0]===0&&T[1]===0?ne.set(0,T[2]>u?1:-1,0):ne.set(O.x,O.z,-O.y),h[ge++]=d*T[0],h[ge++]=d*(T[2]-u),h[ge++]=-d*T[1],g[_e++]=ne.x,g[_e++]=ne.y,g[_e++]=ne.z,_[ve++]=1-r,_[ve++]=1-n}}for(let e=0;e<t;e++)for(let n=0;n<t;n++){let t=he*me*me+e*me+n,r=t+1,i=r+me,a=t+me;de(t,r,i)&&(p[ye++]=t,p[ye++]=r,p[ye++]=i),de(t,i,a)&&(p[ye++]=t,p[ye++]=i,p[ye++]=a)}he++}this.setIndex(new cr(p,1)),this.setAttribute(`position`,new cr(h,3)),this.setAttribute(`normal`,new cr(g,3)),this.setAttribute(`uv`,new cr(_,2)),this.computeBoundingSphere()}};function Bf(e){let t=Math.abs(Z(e,`radius`)),n=Z(e,`segments`),r=+!!Q(e,`smooth`),i=new su;if(t===0)return i.build();let a=new zf(t,n,!0,!0,!0,!0,!0),o=a.getAttribute(`position`),s=n+1,c=s*s,l=o.count/c,u=new Uint32Array(o.count),d=new Map,f=1e5/t,p=1/0;for(let e=0;e<o.count;e+=1){let t=o.getX(e),n=-o.getZ(e),r=o.getY(e);p=Math.min(p,r);let a=`${Math.round(t*f)},${Math.round(n*f)},${Math.round(r*f)}`,s=d.get(a);s===void 0&&(s=i.vertex(t,n,r),d.set(a,s)),u[e]=s}for(let e=0;e<l;e+=1)for(let t=0;t<n;t+=1)for(let a=0;a<n;a+=1){let n=e*c+t*s+a,o=n+1,l=o+s,d=n+s;i.face([u[n],u[o],u[l],u[d]],r)}a.dispose();let m=i.build();for(let e=2;e<m.positions.length;e+=3)m.positions[e]=m.positions[e]-p;return m}var Vf=[`box`,`cone`,`sphere`,`geosphere`,`cylinder`,`tube`,`torus`,`pyramid`,`teapot`,`plane`],Hf=Y(`smooth`,`Smooth`,!0),Uf={box:{label:`Box`,prefix:`Box`,build:Tf,params:[q(`length`,`Length`,50),q(`width`,`Width`,50),q(`height`,`Height`,50,!0),J(`length_segments`,`Length Segs`,1,1,100),J(`width_segments`,`Width Segs`,1,1,100),J(`height_segments`,`Height Segs`,1,1,100)]},cone:{label:`Cone`,prefix:`Cone`,build:If,params:[q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,0),q(`height`,`Height`,50,!0),J(`height_segments`,`Height Segments`,5,1,200),J(`cap_segments`,`Cap Segments`,1,1,100),J(`sides`,`Sides`,24,3,200),Hf]},sphere:{label:`Sphere`,prefix:`Sphere`,build:kf,params:[q(`radius`,`Radius`,25),J(`segments`,`Segments`,32,4,200),Hf]},geosphere:{label:`GeoSphere`,prefix:`GeoSphere`,build:Af,params:[q(`radius`,`Radius`,25),J(`segments`,`Segments`,4,1,32),Hf]},cylinder:{label:`Cylinder`,prefix:`Cylinder`,build:Ff,params:[q(`radius`,`Radius`,25),q(`height`,`Height`,50,!0),J(`height_segments`,`Height Segments`,5,1,200),J(`cap_segments`,`Cap Segments`,1,1,100),J(`sides`,`Sides`,18,3,200),Hf]},tube:{label:`Tube`,prefix:`Tube`,build:Lf,params:[q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,15),q(`height`,`Height`,50,!0),J(`height_segments`,`Height Segments`,5,1,200),J(`cap_segments`,`Cap Segments`,1,1,100),J(`sides`,`Sides`,18,3,200),Hf]},torus:{label:`Torus`,prefix:`Torus`,build:Rf,params:[q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,10),J(`segments`,`Segments`,24,3,200),J(`sides`,`Sides`,12,3,200),Hf]},pyramid:{label:`Pyramid`,prefix:`Pyramid`,build:Df,params:[q(`width`,`Width`,50),q(`depth`,`Depth`,50),q(`height`,`Height`,50,!0)]},teapot:{label:`Teapot`,prefix:`Teapot`,build:Bf,params:[q(`radius`,`Radius`,25),J(`segments`,`Segments`,4,1,32),Hf]},plane:{label:`Plane`,prefix:`Plane`,build:Ef,params:[q(`length`,`Length`,50),q(`width`,`Width`,50),J(`length_segments`,`Length Segs`,4,1,200),J(`width_segments`,`Width Segs`,4,1,200)]}};function Wf(e){return typeof e==`string`&&Vf.includes(e)}function Gf(e,t){return Uf[e].build(t)}var Kf=new Map,qf=64*1024*1024,Jf=0;function Yf(e){switch(e){case`sphere`:case`geosphere`:return{type:`spherical`,axis:2,uTile:1,vTile:1};case`cylinder`:case`cone`:case`tube`:return{type:`cylindrical`,axis:2,uTile:1,vTile:1,caps:!0};case`torus`:return{type:`cylindrical`,axis:2,uTile:1,vTile:1};case`plane`:return{type:`planar`,axis:2,uTile:1,vTile:1};default:return vu}}function Xf(e,t){let n=Kf.get(t);if(n?.kind===e)return Kf.delete(t),Kf.set(t,n),n.mesh;n&&(Kf.delete(t),Jf-=n.bytes);let r=Gf(e,t),i=r.positions.byteLength+r.faceStarts.byteLength+r.faceVertices.byteLength+r.smoothing.byteLength;Kf.set(t,{kind:e,mesh:r,bytes:i}),Jf+=i;for(let[e,n]of Kf){if(Jf<=qf||e===t)break;Kf.delete(e),Jf-=n.bytes}return r}var Zf=[ql(`operation`,`Operation`,[[`union`,`Union`],[`intersection`,`Intersection`],[`subtraction_ab`,`Subtraction (A-B)`],[`subtraction_ba`,`Subtraction (B-A)`]],`subtraction_ab`)],Qf=5e3,$f=2e7,ep=64,tp=class extends Error{},np=1e-5,rp=(e,t)=>e[0]*t[0]+e[1]*t[1]+e[2]*t[2],ip=(e,t,n)=>[e[0]+(t[0]-e[0])*n,e[1]+(t[1]-e[1])*n,e[2]+(t[2]-e[2])*n];function ap(e){let t=0,n=0,r=0;for(let i=0;i<e.length;i+=1){let a=e[i],o=e[(i+1)%e.length];t+=(a[1]-o[1])*(a[2]+o[2]),n+=(a[2]-o[2])*(a[0]+o[0]),r+=(a[0]-o[0])*(a[1]+o[1])}let i=Math.hypot(t,n,r);if(i<1e-12)return;let a=[t/i,n/i,r/i];return{normal:a,w:rp(a,e[0])}}var op=e=>({normal:[-e.normal[0],-e.normal[1],-e.normal[2]],w:-e.w}),sp=e=>({...e,points:[...e.points].reverse(),plane:op(e.plane)});function cp(e,t){if(e.length===0)return;let n=[1/0,1/0,1/0],r=[-1/0,-1/0,-1/0];for(let t of e)for(let e of t.points)for(let t=0;t<3;t+=1)n[t]=Math.min(n[t],e[t]),r[t]=Math.max(r[t],e[t]);return{min:n.map(e=>e-t),max:r.map(e=>e+t)}}var lp=(e,t)=>[0,1,2].every(n=>t.points.some(t=>t[n]>=e.min[n])&&t.points.some(t=>t[n]<=e.max[n])),up=0,dp=1,fp=2,pp=3;function mp(e,t,n,r,i,a,o){let s=0,c=t.points.map(t=>{let n=rp(e.normal,t)-e.w,r=n<-o?fp:n>o?dp:up;return s|=r,r});if(s===up)(rp(e.normal,t.plane.normal)>0?n:r).push(t);else if(s===dp)i.push(t);else if(s===fp)a.push(t);else{let n=[],r=[],o=t.points.length;for(let i=0;i<o;i+=1){let a=(i+1)%o,s=c[i],l=c[a],u=t.points[i],d=t.points[a];if(s!==fp&&n.push(u),s!==dp&&r.push(u),(s|l)===pp){let t=ip(u,d,(e.w-rp(e.normal,u))/rp(e.normal,[d[0]-u[0],d[1]-u[1],d[2]-u[2]]));n.push(t),r.push(t)}}n.length>=3&&i.push({...t,points:n}),r.length>=3&&a.push({...t,points:r})}}var hp=class e{epsilon;work;plane;front;back;polygons=[];box;inverted=!1;constructor(e,t,n){this.epsilon=e,this.work=t,n&&(this.box=cp(n,e),this.build(n))}#e(){if(--this.work.left<0)throw new tp(`The boolean took too much work.`)}#t(){let e=[],t=[this];for(;t.length;){let n=t.pop();e.push(n),n.back&&t.push(n.back),n.front&&t.push(n.front)}return e}invert(){for(let e of this.#t())e.polygons=e.polygons.map(sp),e.plane&&=op(e.plane),[e.front,e.back]=[e.back,e.front];this.inverted=!this.inverted}clip(e){let t=[],n=[];for(let r of e)!this.box||lp(this.box,r)?t.push(r):this.inverted||n.push(r);let r=[[this,t]];for(;r.length;){let[e,t]=r.pop();if(!e.plane){n.push(...t);continue}let i=[],a=[];for(let n of t)this.#e(),mp(e.plane,n,i,a,i,a,this.epsilon);e.back&&r.push([e.back,a]),e.front?r.push([e.front,i]):n.push(...i)}return n}clipTo(e){for(let t of this.#t())t.polygons=e.clip(t.polygons)}all(){return this.#t().flatMap(e=>e.polygons)}build(t){let n=[[this,t]];for(;n.length;){let[t,r]=n.pop();if(r.length===0)continue;t.plane??=r[0].plane;let i=[],a=[];for(let e of r){if(e.plane===t.plane){t.polygons.push(e);continue}this.#e(),mp(t.plane,e,t.polygons,t.polygons,i,a,this.epsilon)}a.length&&n.push([t.back??=new e(this.epsilon,this.work),a]),i.length&&n.push([t.front??=new e(this.epsilon,this.work),i])}}};function gp(e,t,n=np){let r=t,i=t=>{let n=e.positions[t*3],i=e.positions[t*3+1],a=e.positions[t*3+2];return[r[0]*n+r[4]*i+r[8]*a+r[12],r[1]*n+r[5]*i+r[9]*a+r[13],r[2]*n+r[6]*i+r[10]*a+r[14]]},a=r[0]*(r[5]*r[10]-r[6]*r[9])-r[4]*(r[1]*r[10]-r[2]*r[9])+r[8]*(r[1]*r[6]-r[2]*r[5])<0,o=e=>a?e.reverse():e,s,c=0,l=[];for(let t=0;t<cu(e);t+=1){let r=e.faceStarts[t],a=e.faceStarts[t+1],u=c;c+=Math.max(0,a-r-2);let d=o(Array.from({length:a-r},(t,n)=>i(e.faceVertices[r+n]))),f=ap(d);if(!f)continue;let p={smoothing:e.smoothing[t]??0,material:au(e,t),source:t};if(d.every(e=>Math.abs(rp(f.normal,e)-f.w)<=n)){l.push({points:d,plane:f,...p});continue}s??=du(e);for(let t=u;t<c;t+=1){let n=[s[t*3],s[t*3+1],s[t*3+2]];if(n[0]===n[1]||n[1]===n[2])continue;let r=o(n.map(t=>i(e.faceVertices[t]))),a=ap(r);a&&l.push({points:r,plane:a,...p})}}return l}function _p(e,t,n,r=np,i={left:$f}){let a=t.map(e=>({...e,source:-1-e.source}));if(e.length===0||a.length===0)return n===`union`?e.length?[...e]:a:n===`subtraction_ab`?a.length?[]:[...e]:n===`subtraction_ba`?e.length?[]:a:[];let[o,s]=n===`subtraction_ba`?[a,e]:[e,a],c=new hp(r,i,o),l=new hp(r,i,s);return n===`union`?(c.clipTo(l),l.clipTo(c),l.invert(),l.clipTo(c),l.invert(),c.build(l.all()),c.all()):n===`intersection`?(c.invert(),l.clipTo(c),l.invert(),c.clipTo(l),l.clipTo(c),c.build(l.all()),c.invert(),c.all()):(c.invert(),c.clipTo(l),l.clipTo(c),l.invert(),l.clipTo(c),l.invert(),c.build(l.all()),c.invert(),c.all())}function vp(e){let t=0;for(let{mesh:n,matrix:r}of e){if(n.positions.length===0)continue;let{min:e,max:i}=mu(n);for(let n of[e[0],i[0]])for(let a of[e[1],i[1]])for(let o of[e[2],i[2]])t=Math.max(t,Math.abs(r[0]*n+r[4]*a+r[8]*o+r[12]),Math.abs(r[1]*n+r[5]*a+r[9]*o+r[13]),Math.abs(r[2]*n+r[6]*a+r[10]*o+r[14]))}return Math.max(np,t*1e-6)}function yp(e,t){if(Math.max(...e.map(({mesh:e})=>cu(e)))>5e3)return{note:`An operand has more than ${Qf.toLocaleString(`en-US`)} faces, too many for a boolean.`};let n=vp(e);try{let[r,i]=e.map(({mesh:e,matrix:t})=>gp(e,t,n));return{mesh:Cp(_p(r,i,t,n),n)}}catch(e){if(e instanceof tp)return{note:`This boolean takes too long to work out; give its operands fewer faces.`};throw e}}function bp(e,t,n,r){let i=[t[0]-e[0],t[1]-e[1],t[2]-e[2]],a=[n[0]-e[0],n[1]-e[1],n[2]-e[2]],o=rp(i,i),s=rp(i,a)/o;if(s<=1e-9||s>=.999999999)return!1;let c=[a[0]-i[0]*s,a[1]-i[1]*s,a[2]-i[2]*s];return rp(c,c)<r*r*4}function xp(e,t,n,r){if(e.length<2||e.length>ep)return e;let i=[...new Set(e.flat())],a=e.map(e=>e.flatMap((n,a)=>{let o=e[(a+1)%e.length],s=i.filter(e=>e!==n&&e!==o&&bp(t[n],t[o],t[e],r)),c=t[n],l=e=>{let n=t[e];return(n[0]-c[0])**2+(n[1]-c[1])**2+(n[2]-c[2])**2};return[n,...s.sort((e,t)=>l(e)-l(t))]})),o=new Set;for(let e of a)e.forEach((t,n)=>o.add(`${t},${e[(n+1)%e.length]}`));let s=new Map;for(let t of a)for(let n=0;n<t.length;n+=1){let r=t[n],i=t[(n+1)%t.length];if(!o.has(`${i},${r}`)){if(s.has(r))return e;s.set(r,i)}}let c=[],l=new Set(s.keys());for(let r of s.keys()){if(!l.has(r))continue;let i=[];for(let e=r;e!==void 0&&l.has(e);e=s.get(e))l.delete(e),i.push(e);if(s.get(i[i.length-1])!==r||i.length<3)return e;let a=ap(i.map(e=>t[e]));if(!a||rp(a.normal,n)<=0)return e;c.push(i)}return c}function Sp(e,t,n,r){let i=n=>{for(let r=0;r+1<e.length;r+=1){let i=e[r],a=e[r+1];for(let e=i;e<a;e+=1)n(e,t[e],t[e+1<a?e+1:i])}},a=new Set;i((e,t,r)=>a.add(t*n.length+r));let o=[],s=new Set;i((e,t,r)=>{a.has(r*n.length+t)||(o.push([e,t,r]),s.add(t).add(r))});let c=[...s],l=new Map;for(let[e,t,i]of o){let a=n[t],o=n[i],s=e=>[0,1,2].every(t=>e[t]>=Math.min(a[t],o[t])-r&&e[t]<=Math.max(a[t],o[t])+r),u=c.filter(e=>e!==t&&e!==i&&s(n[e])&&bp(a,o,n[e],r)),d=e=>{let t=n[e];return(t[0]-a[0])**2+(t[1]-a[1])**2+(t[2]-a[2])**2};u.length&&l.set(e,u.sort((e,t)=>d(e)-d(t)))}if(l.size===0)return{starts:[...e],vertices:[...t]};let u=[0],d=[];for(let n=0;n+1<e.length;n+=1){for(let r=e[n];r<e[n+1];r+=1)d.push(t[r],...l.get(r)??[]);u.push(d.length)}return{starts:u,vertices:d}}function Cp(e,t=np){let n=new Map,r=[],i=[],a=[0],o=[],s=[],c=[],l=e=>`${Math.round(e[0]/t)},${Math.round(e[1]/t)},${Math.round(e[2]/t)}`,u=new Map;for(let t of e){let e=[];for(let a of t.points){let t=l(a),o=n.get(t);o===void 0&&(o=i.length,n.set(t,o),i.push(a),r.push(a[0],a[1],a[2])),e[e.length-1]!==o&&e[0]!==o&&e.push(o)}if(e.length<3)continue;let a=`${t.source}:${t.plane.normal.join(`,`)}`,o=u.get(a);o?o.loops.push(e):u.set(a,{loops:[e],normal:t.plane.normal,smoothing:t.smoothing,material:t.material})}for(let{loops:e,normal:n,smoothing:r,material:l}of u.values())for(let u of xp(e,i,n,t))o.push(...u),a.push(o.length),s.push(r),c.push(l);let d=Sp(a,o,i,t);return{positions:Float32Array.from(r),faceStarts:Uint32Array.from(d.starts),faceVertices:Uint32Array.from(d.vertices),smoothing:Uint32Array.from(s),...c.some(e=>e!==1)?{materialIds:Uint32Array.from(c)}:{}}}var wp=(e,t)=>[e[0]-t[0],e[1]-t[1],e[2]-t[2]],Tp=(e,t)=>[e[0]+t[0],e[1]+t[1],e[2]+t[2]],Ep=(e,t)=>[e[0]*t,e[1]*t,e[2]*t],Dp=(e,t)=>e[0]*t[0]+e[1]*t[1]+e[2]*t[2],Op=(e,t)=>[e[1]*t[2]-e[2]*t[1],e[2]*t[0]-e[0]*t[2],e[0]*t[1]-e[1]*t[0]],kp=e=>{let t=Math.hypot(e[0],e[1],e[2]);return t>1e-12?[e[0]/t,e[1]/t,e[2]/t]:[0,0,0]},Ap=(e,t,n)=>[e[0]+(t[0]-e[0])*n,e[1]+(t[1]-e[1])*n,e[2]+(t[2]-e[2])*n];function jp(e,t){let n=Ju(e,t)[0];return n&&Mp(n)}function Mp(e){let t=e.points.length/3;if(t<2)return;let n=Array.from({length:t},(t,n)=>[e.points[n*3],e.points[n*3+1],e.points[n*3+2]]),r=[0],i=e.closed?t:t-1;for(let e=1;e<=i;e+=1)r.push(r[e-1]+Math.hypot(...wp(n[e%t],n[e-1])));let a=e.starts.length-1,o=[];for(let n=0;n<a;n+=1){let r=e.starts[n],i=n===a-1&&!e.closed?t-1:e.starts[n+1];for(let e=r;e<i;e+=1)o.push((n+(e-r)/(i-r))/a)}return o.push(1),{points:n,closed:e.closed,lengths:r,spans:o,length:r.at(-1),sharp:Array.from(e.sharp,e=>e===1)}}function Np(e,t,n){let r=n?e.lengths:e.spans,i=n?e.length:1,a=Math.min(1,Math.max(0,t))*i,o=r.length-1,s=0,c=o;for(;c-s>1;){let e=s+c>>1;r[e]<=a?s=e:c=e}let l=r[s+1]-r[s];return{piece:Math.min(s,o-1),t:l>0?Math.min(1,Math.max(0,(a-r[s])/l)):0}}var Pp=(e,t)=>e.points[t%e.points.length];function Fp(e,t,n){let{piece:r,t:i}=Np(e,t,n);return Ap(Pp(e,r),Pp(e,r+1),i)}function Ip(e,t,n){let{piece:r,t:i}=Np(e,t,n),a=t=>kp(wp(Pp(e,t+1),Pp(e,t))),o=e.points.length-+!e.closed,s=a(r);return i<.5&&(r>0||e.closed)?kp(Ap(a((r-1+o)%o),s,.5+i)):i>.5&&(r<o-1||e.closed)?kp(Ap(s,a((r+1)%o),i-.5)):s}function Lp(e,t,n){let r=e.length;if(r<2)return[];let i=e.map((n,i)=>{let a=i>0?wp(n,e[i-1]):t?wp(n,e[r-1]):void 0,o=i<r-1?wp(e[i+1],n):t?wp(e[0],n):void 0;return kp(Tp(a?kp(a):[0,0,0],o?kp(o):[0,0,0]))});for(let t=0;t<r;t+=1)Dp(i[t],i[t])===0&&(i[t]=i[t-1]??kp(wp(e[1],e[0])));let a=(e,t)=>{let n=[0,0,1],r=wp(n,Ep(e,Dp(n,e)));return Math.hypot(...r)<1e-6&&(r=t?wp(t,Ep(e,Dp(t,e))):wp([0,1,0],Ep(e,e[1]))),kp(r)},o=[a(i[0])];for(let t=1;t<r;t+=1){if(!n){o.push(a(i[t],o[t-1]));continue}let r=wp(e[t],e[t-1]),s=Dp(r,r),c=o[t-1],l=i[t-1],u=i[t];if(s<1e-24){o.push(c);continue}let d=(e,t,n)=>wp(e,Ep(t,2/n*Dp(t,e))),f=d(c,r,s),p=wp(u,d(l,r,s)),m=Dp(p,p);o.push(kp(m<1e-24?f:d(f,p,m)))}return e.map((e,t)=>{let n=i[t],r=o[t];return{point:e,tangent:n,binormal:r,normal:kp(Op(r,n))}})}function Rp(e,t,n){let r=Fp(e,t,n),i=Ip(e,t,n),a=[0,0,1],o=wp(a,Ep(i,Dp(a,i)));return Math.hypot(...o)<1e-6&&(o=[0,1,0]),o=kp(o),{point:r,tangent:i,binormal:o,normal:kp(Op(o,i))}}function zp(e,t,n,r){let i=Math.max(e.length,1e-9),a=Math.max(1e-4,r)/i,o=Ip(e,Math.max(0,t-a),n),s=Ip(e,Math.min(1,t+a),n);return Math.atan2(Op(o,s)[2],Dp(o,s))/(2*a*i)}var Bp=[Y(`cap_start`,`Cap Start`,!0),Y(`cap_end`,`Cap End`,!0),J(`shape_steps`,`Shape Steps`,5,0,100),J(`path_steps`,`Path Steps`,5,0,100),Y(`optimize_shapes`,`Optimize Shapes`,!1),Y(`optimize_path`,`Optimize Path`,!1),Y(`adaptive_path`,`Adaptive Path`,!1),Y(`contour`,`Contour`,!0),Y(`banking`,`Banking`,!0),Y(`constant_cross_section`,`Constant Cross-Section`,!0),Y(`flip`,`Flip Normals`,!1),Y(`smooth_length`,`Smooth Length`,!0),Y(`smooth_width`,`Smooth Width`,!0)];function Vp(e,t){return{shapeSteps:Z(e,`shape_steps`),pathSteps:Z(e,`path_steps`),optimizeShapes:Q(e,`optimize_shapes`),optimizePath:Q(e,`optimize_path`),adaptivePath:Q(e,`adaptive_path`),contour:Q(e,`contour`),banking:Q(e,`banking`),constantCrossSection:Q(e,`constant_cross_section`),capStart:Q(e,`cap_start`),capEnd:Q(e,`cap_end`),flip:Q(e,`flip`),smoothLength:Q(e,`smooth_length`),smoothWidth:Q(e,`smooth_width`),...t.scale?.on?{scale:t.scale.points}:{},...t.twist?.on?{twist:t.twist.points}:{}}}function Hp(e,t){if(e.length===0)return 0;if(t<=e[0][0])return e[0][1];for(let n=1;n<e.length;n+=1){let[r,i]=e[n],[a,o]=e[n-1];if(t<=r)return r===a?i:o+(i-o)*(t-a)/(r-a)}return e.at(-1)[1]}function Up(e,t,n){let r=t?[...e,e[0]]:e,i=[0];for(let e=1;e<r.length;e+=1)i.push(i[e-1]+Math.hypot(r[e][0]-r[e-1][0],r[e][1]-r[e-1][1],r[e][2]-r[e-1][2]));let a=i.at(-1),o=[],s=0;for(let e=0;e<n;e+=1){let c=a*e/(t?n:Math.max(1,n-1));for(;s<r.length-2&&i[s+1]<c;)s+=1;let l=i[s+1]-i[s],u=l>0?(c-i[s])/l:0,d=r[s],f=r[s+1]??d;o.push([d[0]+(f[0]-d[0])*u,d[1]+(f[1]-d[1])*u,d[2]+(f[2]-d[2])*u])}return o}var Wp=e=>Array.from({length:e.points.length/3},(t,n)=>[e.points[n*3],e.points[n*3+1],e.points[n*3+2]]);function Gp(e,t,n,r){let i=r?e:e.map(()=>!0),a=0;if(t){for(let e=0;e<n;e+=1)if(i[e]){a=e;break}}let o=Array(n).fill(0),s=0;for(let e=0;e<n;e+=1){let t=(a+e)%n;e>0&&i[t]&&(s+=1),o[t]=s}let c=s+1;return o.map(e=>t&&c>1&&c%2==1&&e===c-1?2:e%2)}function Kp(e,t,n){let r=new su,i=Ju(e,{steps:n.pathSteps,optimize:n.optimizePath,adaptive:n.adaptivePath})[0],a=i&&Mp(i);if(!a)return{mesh:r.build(),note:`The path needs a spline of two knots or more.`};if(t.length===0)return{mesh:r.build(),note:`Get a shape to loft along the path.`};let o=[...t].sort((e,t)=>e.at-t.at),s={steps:n.shapeSteps,optimize:n.optimizeShapes,adaptive:!1},c=o.map(e=>Ju(e.shape,s)),l=Math.min(...c.map(e=>e.length)),u=l<Math.max(...c.map(e=>e.length))?`The shapes have different numbers of splines; the loft uses the ${l} they all have.`:void 0;if(l===0)return{mesh:r.build(),note:`The shapes have no splines of two knots or more.`};let d=Array.from({length:l},(e,t)=>{let n=c.map(e=>e[t]),r=n[0].closed,i=n.map(e=>e.points.length/3);n.some(e=>e.closed!==r)&&(u??=`Open and closed splines cannot blend; the loft keeps to the first shape's.`);let a=i.every(e=>e===i[0])&&n.every(e=>e.closed===r),o=Math.max(...i);return{closed:r,sharp:a?Array.from(n[0].sharp,e=>e===1):Array(o).fill(!1),shapes:n.map(e=>a?Wp(e):Up(Wp(e),e.closed,o))}}),f=a.points.map((e,t)=>({point:e,fraction:a.length>0?a.lengths[t]/a.length:0,sharp:a.sharp[t]??!1}));for(let e of o){let t=Math.min(1,Math.max(0,e.at/100))*(a.closed?.999999:1);if(f.some(e=>Math.abs(e.fraction-t)<1e-6))continue;let n=f.findIndex(e=>e.fraction>t),r=n<0?a.closed?{point:a.points[0],fraction:1}:void 0:f[n],i=f[(n<0?f.length:n)-1];if(!r)continue;let o=(t-i.fraction)/(r.fraction-i.fraction),s=[0,1,2].map(e=>i.point[e]+(r.point[e]-i.point[e])*o);f.splice(n<0?f.length:n,0,{point:s,fraction:t,sharp:!1})}let p=Lp(f.map(e=>e.point),a.closed,n.banking),m=n.contour?p:p.map(e=>({...p[0],point:e.point})),h=[],g=[];f.forEach((e,t)=>{let i=e.fraction*100,s=m[t],c=0;for(;c+1<o.length&&o[c+1].at<=i;)c+=1;let l=Math.min(o.length-1,o[c].at<i?c+1:c),u=o[l].at-o[c].at,p=u>0?Math.min(1,Math.max(0,(i-o[c].at)/u)):0,_=n.scale?Hp(n.scale,i)/100:1,v=n.twist?Hp(n.twist,i)*Math.PI/180:0,y=Math.cos(v),b=Math.sin(v),x;if(n.constantCrossSection&&t>0&&(t<f.length-1||a.closed)){let n=f[t-1].point,r=f[(t+1)%f.length].point,i=kp([e.point[0]-n[0],e.point[1]-n[1],e.point[2]-n[2]]),a=kp([r[0]-e.point[0],r[1]-e.point[1],r[2]-e.point[2]]),o=Math.acos(Math.max(-1,Math.min(1,i[0]*a[0]+i[1]*a[1]+i[2]*a[2])))/2,c=kp([a[0]-i[0],a[1]-i[1],a[2]-i[2]]),l=[c[0]*s.normal[0]+c[1]*s.normal[1]+c[2]*s.normal[2],c[0]*s.binormal[0]+c[1]*s.binormal[1]+c[2]*s.binormal[2]],u=Math.hypot(...l);o>1e-4&&u>1e-6&&(x={direction:[l[0]/u,l[1]/u],by:1/Math.max(Math.cos(o),.25)})}let S=[],C=[];for(let e of d){let t=e.shapes[c],n=e.shapes[l],i=[],a=[];for(let e=0;e<t.length;e+=1){let o=t[e],c=n[e]??o,l=(o[0]+(c[0]-o[0])*p)*_,u=(o[1]+(c[1]-o[1])*p)*_,d=o[2]+(c[2]-o[2])*p;if([l,u]=[l*y-u*b,l*b+u*y],x){let e=l*x.direction[0]+u*x.direction[1];l+=(x.by-1)*e*x.direction[0],u+=(x.by-1)*e*x.direction[1]}a.push([l,u]),i.push(r.vertex(...[0,1,2].map(e=>s.point[e]+s.normal[e]*l+s.binormal[e]*u+s.tangent[e]*d)))}S.push(i),C.push(a)}h.push(S),g.push(C)});let _=$u(d.map((e,t)=>e.closed?g[0][t]:void 0).filter(e=>e!==void 0)),v=0,y=a.closed?f.length:f.length-1,b=Gp(f.map(e=>e.sharp),a.closed,y,n.smoothLength);if(d.forEach((e,t)=>{let i=(e.closed&&_[v++])!==n.flip,a=e.shapes[0].length,o=e.closed?a:a-1,s=Gp(e.sharp,e.closed,o,n.smoothWidth);for(let e=0;e<y;e+=1){let n=h[e][t],c=h[(e+1)%h.length][t];for(let t=0;t<o;t+=1){let o=(t+1)%a,l=[n[t],n[o],c[o],c[t]];r.face(i?l.reverse():l,1<<s[t]*3+b[e])}}}),!a.closed){let e=d.flatMap((e,t)=>e.closed?[t]:[]),t=(t,i)=>{let a=e.map(e=>g[t][e]);for(let o of ed(a)){let a=o.map(([n,r])=>h[t][e[n]][r]);r.face(i===n.flip?a.reverse():a,0)}};n.capStart&&t(0,!1),n.capEnd&&t(h.length-1,!0)}return{mesh:r.build(),...u?{note:u}:{}}}var qp=2048,Jp=1901,Yp=-483,Xp=`SwEgAAAAiwIAACEAAAA1AwIABAA1Af4AAQAC/gABAAIAAAE1AQAAAQYANQHVBQEAAtUFAQACRgMB7AHhAQFKAeEBATUBRgMBIgAAAK4DAgAEAG8B1QUBbwGqAwHFAKoDAcUA1QUBBADpAtUFAekCqgMBPwKqAwE/.AtUFASMAAAC0BgIABAAXBIUDAfQChQMBoAI3AgHFAzcCARwAgQO+BQEZAx8EAT0EHwQBpgS+BQFGBb4FAd8EHwQBFwYfBAEXBoUDAbgEhQMBZgQ3AgGkBTcCAaQFngEBPwSeAQHXAwAAATcDAAABngOeAQF5Ap4B.ARICAAABcQEAAAHZAZ4BAZ4AngEBngA3AgH+ATcCAVIChQMBEAGFAwEQAR8EAXkCHwQB3wK+BQEkAAAAFwUDACIAtALT/gFQAtP+AU8CAAAB5gECAAAUAS8AAKoAXAABqgAQAQEQAdAAAOEBjwAAUAKOAAFQAlYC.AXMBegIAqgAmAwCqALwDAaoAXwQAhAEbBQBQAikFAVACFAYBtAIUBgG0AiwFAREDKAUAvwMJBQASBO4EARIEPwQBvwNpBAAQA5cEALQCmwQBtALwAgGXA80CAG0EGQIAbQR9AQFtBNQAAIoDEQAAtAICAAEHAFAC.AgMBUAKcBAHcAY8EAGIBJQQAYgHNAwFiAXcDANMBFwMABwC0AkICAbQCkQABMwOiAAC0AxABALQDagEBtAPCAQA5AyoCACUAAACaBwUADADRBZECAXoFkQIAFwX9AQAXBXkBARcF9wAAegViAADRBWIAASYGYgAA.iQb3AACJBnkBAYkG/AEAJgaRAgAMANEFEAMBbwYQAwApBzQCACkHeQEBKQe+AABuBuP/ANEF4/8BMQXj/wB3BL4AAHcEeQEBdwQ1AgAyBRADAAwAyQFxBQFzAXEFABAB3AQAEAFaBAEQAdYDAHIBQgMAyQFCAwEg.AkIDAIMC1gMAgwJaBAGDAtsEAB8CcQUABABQBfAFAfAF8AUBSgLj/wGqAeP/AQwAyQHwBQFnAvAFACMDFQUAIwNaBAEjA50DAGgCwwIAyQHDAgEqAcMCAHEAngMAcQBaBAFxABQFACsB8AUAJgAAAD0GAgAKAPIB.IwMBlwHSAgBCATECAEIB2QEBQgFHAQAWAoUAALYChQABFQOFAAC7A8QAAAQEBAEBJwB/ApMDAXsEiwEBtgTkAQD4BK8CAP4EIQMBuAUhAwGsBZ0CAEQFmwEA5wQdAQH+BQAAAQIFAAABcwSTAAELBDoAACcD4/8A.pALj/wGzAeP/AIEA9gAAgQDNAQGBAE0CAAcBLgMAjQGRAwFdAdADACsBTQQAKwGJBAErASsFAAkC8AUAwQLwBQEUA/AFALkDzAUADgSoBQEOBPIEAbcDIQUAGQNSBQDVAlIFAWwCUgUA6QHjBADpAYsEAekBWAQA.JALxAwAnAAAAMwIBAAQAbwHVBQFvAaoDAcUAqgMBxQDVBQEoAAAAHwMBAA4AewISBgH1ASwFAHMBagMAcwGDAgFzAZwBAPYB1/8AewLy/gHbAfL+AUUB3f8AsACjAQCwAIMCAbAAYgMARAEmBQDbARIGASkAAAAf.AwEADgCkABIGAUQBEgYB2gEmBQBvAmIDAG8CgwIBbwKjAQDaAd3/AEQB8v4BpADy/gEpAdf/AKwBnAEArAGDAgGsAWoDACkBLAUAKgAAAAAEAQASAMMD3wQBXAIdBAHDA1oDAYkD+AIBOQLDAwE5AkoCAccBSgIB.xwHDAwF3APgCAT0AWgMBpAEdBAE9AN8EAXcAQgUBxwF3BAHHAfAFATkC8AUBOQJ3BAGJA0IFASsAAAC0BgEADACuAwQFAa4D1wIB2wXXAgHbBS0CAa4DLQIBrgMAAAEGAwAAAQYDLQIB2QAtAgHZANcCAQYD1wIB.BgMEBQEsAAAAiwIBAAYA8AD+AAHDAf4AAcMBUgABHwES/wGeABL/AfAAUgABLQAAAOMCAQAEAGQAgwIBfwKDAgF/At8BAWQA3wEBLgAAAIsCAQAEANsA/gABrgH+AAGuAQAAAdsAAAABLwAAALICAQAEAAgC1QUB.sgLVBQGqAEL/AQAAQv8BMAAAABcFAgAMAIsCUAUB7wFQBQBSAR0EAFIB6QIBUgG2AQDvAYMAAIsCgwABKAODAADFA7YBAMUD6QIBxQMdBAAoA1AFAAwAiwLwBQGGA/AFAI8EYwQAjwTpAgGPBHABAIYD4/8AiwLj./wGQAeP/AIcAcAEAhwDpAgGHAGMEAJAB8AUAMQAAABcFAQALAP4AqgABSAKqAAFIAh0FAeEA1QQB4QCNBQFGAtUFARAD1QUBEAOqAAFaBKoAAVoEAAAB/gAAAAEyAAAAFwUBAB0AiQGqAAFKBKoAAUoEAAABlgAA.AAGWAKoAAQkBIQEAlgKyAgDJAuwCASoDWQMAdwPwAwB3AzkEAXcDsAQA0AJGBQBKAkYFAesBRgUAGAEEBQCgAMEEAaAAjQUBGgG+BQDuAfAFAEYC8AUBLgPwBQBCBAgFAEIERgQBQgTqAwD9A0UDAKID1QIBiQO4.AgB9AqMBADMAAAAXBQEAKQA/AyUDAdADBgMAcwRCAgBzBLIBAXME1QAAQwPj/wArAuP/Ac0B4/8ABgEIAACcAC0AAZwA8AAB8AC/AAC4AY0AACUCjQAB4wKNAACqAyMBAKoDsgEBqgM2AgDxAssCAEwCywIBngHL.AgGeAXEDAVQCcQMB6QJxAwCHA+gDAIcDWAQBhwPLBADkAkYFAEwCRgUB+QFGBQA7ASIFAMkA/AQByQCwBQE8AdAFAAUC8AUAXgLwBQFEA/AFAFAEHwUAUARtBAFQBPEDAMIDRgMANAAAABcFAgADAAYDJQUBCAEI.AgEGAwgCAQsA0QLVBQHPA9UFAc8DCAIBpAQIAgGkBGABAc8DYAEBzwMAAAEGAwAAAQYDYAEBZABgAQFkACMCATUAAAAXBQEAHgDdANUFAfYD1QUB9gMrBQGWASsFAZYBvQMBwgHMAwAaAtsDAEYC2wMBQAPbAwBk.BMkCAGQE3wEBZATuAAA4A+P/ACcC4/8ByQHj/wAGAQMAAJ4AIwABngDuAAH4AL0AALgBjQAAIwKNAAHQAo0AAJoDQwEAmgPfAQGaA3sCANACMQMAIwIxAwHSATEDADEBDQMA3QDnAgE2AAAAFwUCAAwApAI7AwEc.AjsDAH0BgQIAfQHfAQF9AT4BABwCgwAApAKDAAEsA4MAAMsDPgEAywPfAQHLA4ECACwDOwMAGQA1BLQFATUE/AQB6QMgBQBOA0YFAAIDRgUBOgJGBQBnATgEAFgBJwMBkwF+AwBFAtsDALAC2wMBkQPbAwCWBMoC.AJYE3wEBlgT5AACGA+P/AKQC4/8BoQHj/wCPAHABAI8A6QIBjwBLBADfAfAFAPoC8AUBRgPwBQDhA9IFADcAAAAXBQEABwCoANUFAWgE1QUBaAR/BQFKAgAAAXcBAAABdQMrBQGoACsFATgAAAAXBQMADACLAsUC.AfsBxQIAVgErAgBWAaQBAVYBHQEA+wGDAACLAoMAARsDgwAAwQMeAQDBA6QBAcEDKwIAHAPFAgAYAMEBGwMBPwE7AwCuAO0DAK4AbQQBrgAgBQCtAfAFAIsC8AUBagPwBQBoBCAFAGgEbQQBaATtAwDXAzsDAFYD.GwMB6AP5AgCLBDMCAIsEpAEBiwTLAACCA+P/AIsC4/8BlAHj/wCLAMsAAIsApAEBiwAzAgAvAfkCAAwAdwFaBAF3AeYDAAgCZAMAiwJkAwENA2QDAKAD5gMAoANaBAGgA84EAA0DUAUAiwJQBQEIAlAFAHcBzgQA.OQAAABcFAgAZAOEAHwAB4QDXAAEtAbMAAMkBjQAAFAKNAAHcAo0AAK8DmgEAvgOsAgGEA1YCANIC+gEAZgL6AQGGAfoBAIEACQMAgQD0AwGBANoEAJEB8AUAcwLwBQF2A/AFAIcEYwQAhwTpAgGHBIgBADgD4/8A.HQLj/wHRAeP/ADUBAQAADABzApgCAfsCmAIAmgNSAwCaA/QDAZoDlQQA+wJQBQBzAlAFAesBUAUATAGVBABMAfQDAUwBUgMA6wGYAgA6AAAAsgICAAQA8AD+AAHDAf4AAcMBAAAB8AAAAAEEAPAAIwQBwwEjBAHD.ASUDAfAAJQMBOwAAALICAgAEAPAAIwQBwwEjBAHDASUDAfAAJQMBBgDwAP4AAcMB/gABwwFSAAEfARL/AZ4AEv8B8ABSAAE8AAAAtAYBAAcA2wXwAwHTAYECAdsFFAEB2wVeAAHZAC8CAdkA1QIB2wWmBAE9AAAA.tAYCAAQA2QCiAwHbBaIDAdsF+gIB2QD6AgEEANkACgIB2wUKAgHbBWABAdkAYAEBPgAAALQGAQAHANkA8AMB2QCmBAHbBdUCAdsFLwIB2QBeAAHZABQBAd8EgQIBPwAAAD8EAgAEAIcB/gABUgL+AAFSAgAAAYcB.AAABIQBMApEBAY0BkQEBjQErAgGNAZACAMUBEgMAHwJoAwF5AsEDAbIC9gMA5QJUBADlAoUEAeUC3gQAYgJMBQD2AUwFAacBTAUA9AAGBQCTAMMEAZMAfwUB8QC4BQCyAfAFABkC8AUB0QLwBQCwAy4FALADjwQB.sANDBABoA7oDAA4DZAMBtgIOAwGHAt8CAGACqgIAWAKRAgFSAnwCAEwCQAIATAIMAgFAAAAAAAgCAAwA+gIZAgH6AooBAIgD5wAABATnAAF/BOcAAAwFiwEADAUZAgEMBaUCAHwESgMAAgRKAwGJA0oDAPoCpgIA.QQAbBe4AAd8EoQAARARYAADdA1gAATEDWAAAWgJRAQBaAhkCAVoC4QIAMgPbAwDdA9sDAUQE2wMA4ASQAwAbBUQDARsFxwMBqgXHAwGqBecAATwG/QAA4QbcAQDhBo0CAeEG+AIAoga0AwBiBgQEAfoFhwQAzwQS.BQAfBBIFAaQDEgUAwgLRBABiApEEAcUBKwQAFAHgAgAUAR8CARQBgAEAhwFqAAD0AQAAAV0CmP8AcQMr/wAOBCv/AY8EK/8AiAWC/wDwBdP/AUoGZP8BzQUD/wCmBJz+AA4EnP4BVQOc/gANAh//AI0BnP8BDQEZ.AACHAGIBAIcAHwIBhwDVAgAPAR8EAI0BnAQBDgIbBQBgA6IFAB0EogUB8QSiBQBcBvQEANcGVAQBIgfyAwBxBwwDAHEHkQIBcQeKAQAzBloAABsFVAABQQAAAHkFAgADALwCDgUBqgEnAgHPAycCAQgASgLVBQEv.A9UFAWgFAAABlgQAAAEOBH8BAW0BfwEB5QAAAAEQAAAAAUIAAAB9BQMACQCTAckCAZMBpgAB1wKmAAF6A6YAABcELQEAFwS4AQEXBEQCAHoDyQIA1wLJAgEJAJMBLwUBkwFtAwG+Am0DAVIDbQMA4wPcAwDjA04E.AeMDvwQAUgMvBQC+Ai8FAQ8AyQDVBQHNAtUFAbQD1QUArgQVBQCuBGQEAa4E2wMALgQ5AwCyAyUDAUcEBQMA7AQ6AgDsBKIBAewE2gAA3AMAAADhAgAAAckAAAABQwAAAJYFAQAaACcFYgUBJwWNBAHBBOwEANoD.SgUAWANKBQFYAkoFAEgBEQQASAHpAgFIAcIBAFgCiQAAWAOJAAHaA4kAAMEE5wAAJwVGAQEnBXMAAb0EKwAA0APj/wBMA+P/AfkB4/8AcwCCAQBzAOkCAXMAUQQA+QHwBQBMA/AFAdID8AUAvwSpBQBEAAAAKQYC.AAkAkwEvBQGTAaYAAYcCpgABvAOmAADbBL4BANsE7AIB2wQYBAC8Ay8FAIcCLwUBCQDJANUFAWgC1QUBGgTVBQCwBWwEALAF7AIBsAVqAQAYBAAAAGgCAAAByQAAAAFFAAAADgUBAAwAyQDVBQF5BNUFAXkEKwUB.kwErBQGTAXEDAVoEcQMBWgTHAgGTAccCAZMBqgABiwSqAAGLBAAAAckAAAABRgAAAJoEAQAKAMkA1QUBIwTVBQEjBCsFAZMBKwUBkwFzAwHjA3MDAeMDyQIBkwHJAgGTAQAAAckAAAABRwAAADMGAQAeAMME1QAB.wwRmAgF5A2YCAXkDDAMBiwUMAwGLBYsAARYFOAAA/APj/wBcA+P/Af4B4/8AcwB8AQBzAOkCAXMAVwQA/gHwBQBcA/AFAe4D8AUA9QSoBQBkBWIFAWQFiwQB9ATqBAD4A0oFAG0DSgUBWwJKBQBIARgEAEgB6QIB.SAG7AQBbAokAAG0DiQAB2AOJAACABK4AAEgAAAAEBgEADADJANUFAZMB1QUBkwFxAwFxBHEDAXEE1QUBOwXVBQE7BQAAAXEEAAABcQTHAgGTAccCAZMBAAAByQAAAAFJAAAAXAIBAAQAyQDVBQGTAdUFAZMBAAAB.yQAAAAFKAAAAXAIBAAwAyQDVBQGTAdUFAZMBaAABkwFa/wDGAGb+AOP/Zv4Blv9m/gGW/xD/AdX/EP8BWwAQ/wDJAKb/AMkAaAABSwAAAD8FAQALAMkA1QUBkwHVBQGTAV4DATEE1QUBNQXVBQFQAh0DAWoFAAAB.YAQAAAGTAc8CAZMBAAAByQAAAAFMAAAAdQQBAAYAyQDVBQGTAdUFAZMBqgABagSqAAFqBAAAAckAAAABTQAAAOcGAQANAMkA1QUB9gHVBQFzA90BAfIE1QUBHwbVBQEfBgAAAVoFAAABWgUfBQHZAx8BAQ4DHwEB.jQEfBQGNAQAAAckAAAABTgAAAPwFAQAKAMkA1QUB2QHVBQFvBPQAAW8E1QUBMwXVBQEzBQAAASMEAAABjQHhBAGNAQAAAckAAAABTwAAAEwGAgAMACcDTAUBSwJMBQBIAQQEAEgB6QIBSAHPAQBLAocAACcDhwAB.AwSHAAAEBc8BAAQF6QIBBAUEBAADBEwFAAwAJwPwBQFhBPAFANkFSwQA2QXpAgHZBYgBAGEE4/8AJwPj/wHsAeP/AHMAhwEAcwDpAgFzAEsEAOwB8AUAUAAAANMEAgAJAJMBLwUBkwH+AgGRAv4CAR4D/gIAuAOQ.AwC4AxcEAbgDnQQAHgMvBQCRAi8FAQsAyQDVBQGRAtUFAYwD1QUAjQTyBACNBBcEAY0EOgMAjANYAgCRAlgCAZMBWAIBkwEAAAHJAAAAAVEAAABMBgIADAAnA0wFAUsCTAUASAEEBABIAekCAUgBzwEASwKHAAAn.A4cAAQMEhwAABAXPAQAEBekCAQQFBAQAAwRMBQASAEIEGwABTAX4/gFYBPj+AXsD5/8BWgPl/wA3A+P/ACcD4/8B7AHj/wBzAIgBAHMA6QIBcwBLBADsAfAFACcD8AUBYQTwBQDZBUsEANkF6QIB2QXlAQAIBXMA.AFIAAACPBQIAFACNA7wCAc4DpgIASQQWAgCHBJgBAVQFAAABewQAAAG8A38BAXIDFQIA5wJ3AgBvAncCAZMBdwIBkwEAAAHJAAAAAckA1QUBkQLVBQGRA9UFAI0E/wQAjQQnBAGNBJoDAAoE4AIACQCTAS8FAZMB.HQMBkQIdAwEjAx0DALgDpAMAuAMnBAG4A6oEACMDLwUAkQIvBQFTAAAAFAUBACgASASkBQFIBN8EAdUDFgUACQNMBQCqAkwFAQUCTAUAUgHMBABSAVYEAVIB8wMAyQGOAwBvAm8DAekCVgMBywMrAwCiBFICAKIE.nAEBogTDAAB/A+P/AGYC4/8B/AHj/wANARMAAI0AQgABjQASAQEIAc0AAPQBhwAAZgKHAAETA4cAAM8DDwEAzwONAQHPA/sBAEgDdwIArgKWAgEzAq4CAVEB2wIAhwCbAwCHAEYEAYcADAUAngHwBQCTAvAFAfwC.8AUA1gPKBQBUAAAA4wQBAAgA+v/VBQHpBNUFAekEKwUB1wIrBQHXAgAAAQwCAAABDAIrBQH6/ysFAVUAAADbBQEAEgCyANUFAX0B1QUBfQFKAgF9AVoBACsChwAA7gKHAAGwA4cAAF4EWgEAXgRKAgFeBNUFASkF.1QUBKQUxAgEpBQ0BAAgE4/8A7gLj/wHTAeP/ALIADQEAsgAxAgFWAAAAeQUBAAcASgIAAAEQANUFAeMA1QUBvALsAAGWBNUFAWgF1QUBLwMAAAFXAAAA6QcBAA0ARADVBQEQAdUFAUoC5wABgwPVBQFmBNUFAaAF.5wAB2QbVBQGmB9UFAS8GAAABMQUAAAH2AxAFAbgCAAABugEAAAFYAAAAewUBAAwAgQDVBQFaAdUFAc0CqgMBQgTVBQEbBdUFATsDCAMBOwUAAAFiBAAAAb4CewIBFwEAAAE9AAAAAVICHQMBWQAAAOMEAQAJAPz/.1QUB1QDVBQFzAm8DAQ4E1QUB5wTVBQHXAscCAdcCAAABDAIAAAEMAscCAVoAAAB7BQEACgBzANUFAQgF1QUBCAU7BQFYAaoAAR8FqgABHwUAAAFcAAAAAVwAmgABDAQrBQFzACsFAVsAAAAfAwEACACwABQGAVgC.FAYBWAKFBQFoAYUFAWgBgf8BWAKB/wFYAvL+AbAA8v4BXAAAALICAQAEAKoA1QUBsgJC/wEIAkL/AQAA1QUBXQAAAB8DAQAIAG8CFAYBbwLy/gHHAPL+AccAgf8BtgGB/wG2AYUFAccAhQUBxwAUBgFeAAAAtAYB.AAcAvAPVBQHbBagDARIFqAMBWgMzBQGiAagDAdkAqAMB+ALVBQFfAAAAAAQBAAQAFASs/gEUBB3+Aez/Hf4B7P+s/gFgAAAAAAQBAAQAbwFmBgGJAvAEAfAB8AQBqgBmBgFhAAAA5wQCAAsAvgIzAgHfATMCADMB.zQEAMwFSAQEzAfAAALQBfQAAIwJ9AAG8An0AAHUDVgEAdQMKAgF1AzMCARsALQR/AgEtBAAAAXUDAAABdQOqAAE2A0QAAHoC4/8A8gHj/wFGAeP/AHsApAAAewBGAQF7AAMCAHgBwwIAcwLDAgF1A8MCAXUD1QIB.dQNUAwDOAt8DADcC3wMB1wHfAwAhAbEDAM0AgwMBzQAtBAEyAVQEAPABewQASgJ7BAE9A3sEAC0EfwMAYgAAABQFAgAMAOUDLwIB5QP6AgA+A+EDAKwC4QMBGgLhAwBzAfoCAHMBLwIBcwFkAQAaAn0AAKwCfQAB.PgN9AADlA2QBABEAcwG2AwGtARoEAF4CewQA2QJ7BAGlA3sEAKQENwMApAQvAgGkBCcBAKUD4/8A2QLj/wFeAuP/AK0BRAAAcwGoAAFzAQAAAboAAAABugAUBgFzARQGAWMAAABmBAEAGgDnAzUEAecDiQMBmQO0.AwD8At8DAKwC3wMB+QHfAwAzAfwCADMBLwIBMwFiAQD5AX8AAKwCfwAB/AJ/AACZA6oAAOcD1QAB5wMrAAGaAwcAAPUC4/8AmALj/wGbAeP/AHEAIQEAcQAvAgFxAEEDAJ4BewQApAJ7BAH5AnsEAJsDWAQAZAAA.ABQFAgARAKIDtgMBogMUBgFaBBQGAVoEAAABogMAAAGiA6gAAWgDRAAAtwLj/wA7AuP/AXAB4/8AcQAnAQBxAC8CAXEANwMAcAF7BAA7AnsEAbcCewQAaAMaBAAMAC8BLwIBLwFkAQDWAX0AAGgCfQAB+gJ9AACi.A2QBAKIDLwIBogP6AgD6AuEDAGgC4QMB1gHhAwAvAfoCAGUAAADsBAIAFQB/BF4CAX8EBAIBMQEEAgE9AUYBAAoCfwAAwQJ/AAErA38AAPIDswAAVATnAAFUBDkAAfEDDwAAIQPj/wC2AuP/AaoB4/8AcQAbAQBx.ACUCAXEAOAMAmgF7BACWAnsEAXgDewQAfwRYAwAHAMcDlAIBxQMrAwAgA98DAJgC3wMB/gHfAwBFATEDADcBkwIBZgAAANECAQAUAPgCFAYB+AJ7BQFIAnsFAeUBewUAmAErBQCYAcMEAZgBYAQBxwJgBAHHAtED.AZgB0QMBmAEAAAHfAAAAAd8A0QMBLwDRAwEvAGAEAd8AYAQB3wCuBAHfAGkFAI0BFAYASgIUBgFnAAAAFAUCAAwAogM9AgGiAwUDAP0C4QMAaALhAwHUAeEDAC8BBQMALwE9AgEvAXYBANQBmgAAaAKaAAH9ApoA.AKIDdgEAHQBaBIsAAVoEbf8AXANW/gBWAlb+AfUBVv4ASQFz/gD4AJH+AfgARP8BSQEY/wDnAe7+ADkC7v4B7gLu/gCiA6v/AKIDagABogPFAAFpA2IAALcCAAAAOwIAAAFtAQAAAHEAOgEAcQA9AgFxAEEDAG0B.ewQAOwJ7BAG3AnsEAGkDGQQAogO2AwGiA2AEAVoEYAQBaAAAABIFAQAUAGQEpAIBZAQAAAGsAwAAAawDngIBrAM9AwAwA9sDALQC2wMBHwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAFAYBcwEUBgFzAbIDAbUB.FwQAaAJ7BADdAnsEAZ4DewQAZASMAwBpAAAAOQICAAQAwQBgBAF5AWAEAXkBAAABwQAAAAEEAMEAFAYBeQEUBgF5ASsFAcEAKwUBagAAADkCAgAMAMEAYAQBeQFgBAF5Aez/AXkBFv8A1gBW/gAhAFb+Adv/Vv4B.2//y/gEMAPL+AXUA8v4AwQBT/wDBAOz/AQQAwQAUBgF5ARQGAXkBKwUBwQArBQFrAAAAogQBAAsAugAUBgFzARQGAXMBfQIBmANgBAGDBGAEATECVAIBnAQAAAGsAwAAAXMBIwIBcwEAAAG6AAAAAWwAAAA5AgEA.BADBABQGAXkBFAYBeQEAAAHBAAAAAW0AAADLBwEAIwApBIkDAW4EBQQALgV7BACwBXsEAV8GewQAHQeGAwAdB6QCAR0HAAABZAYAAAFkBp4CAWQGPwMA8gXbAwB9BdsDAe4E2wMASAQdAwBIBHkCAUgEAAABjwMA.AAGPA54CAY8DQAMAHQPbAwCmAtsDARkC2wMAcwEcAwBzAXkCAXMBAAABugAAAAG6AGAEAXMBYAQBcwGyAwGyARkEAGICewQA2wJ7BAFVA3sEAAAE/wMAbgAAABIFAQAUAGQEpAIBZAQAAAGsAwAAAawDngIBrAM9.AwAwA9sDALQC2wMBHwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAYAQBcwFgBAFzAbIDAbUBFwQAaAJ7BADdAnsEAZ4DewQAZASMAwBvAAAA5QQCAAwAcwLfAwHfAd8DADMB+AIAMwEvAgEzAWYBAN4BfwAAcwJ/.AAEGA38AALIDZwEAsgMvAgGyA/YCAAYD3wMADABzAnsEAWMDewQAdQRDAwB1BC8CAXUEHAEAYwPj/wBzAuP/AYIB4/8AcQAcAQBxAC8CAXEAQwMAggF7BABwAAAAFAUCABEAcwGoAAFzAVb+AboAVv4BugBgBAFz.AWAEAXMBtgMBrQEaBABeAnsEANkCewQBpQN7BACkBDcDAKQELwIBpAQnAQClA+P/ANkC4/8BXgLj/wCtAUQAAAwA5QMvAgHlA/oCAD4D4QMArALhAwEaAuEDAHMB+gIAcwEvAgFzAWQBABoCfQAArAJ9AAE+A30A.AOUDZAEAcQAAABQFAgAMAC8BLwIBLwFkAQDWAX0AAGgCfQAB+gJ9AACiA2QBAKIDLwIBogP6AgD6AuEDAGgC4QMB1gHhAwAvAfoCABEAogOoAAFoA0QAALcC4/8AOwLj/wFwAeP/AHEAJwEAcQAvAgFxADcDAHAB.ewQAOwJ7BAG3AnsEAGgDGgQAogO2AwGiA2AEAVoEYAQBWgRW/gGiA1b+AXIAAABKAwEAEgBKA7QDASsDxgMA4gLXAwC2AtcDARoC1wMAcwEMAwBzAU4CAXMBAAABugAAAAG6AGAEAXMBYAQBcwGyAwGtARgEAGcC.ewQA7AJ7BAH/AnsEAC0DdgQASQNxBAFzAAAAKwQBACgAiwM/BAGLA5EDAT0DuQMAlQLhAwA7AuEDAbIB4QMAKQGNAwApATkDASkB+QIAiwGwAgAfAo8CAV4CgQIBIgNXAgDHA74BAMcDNQEBxwOZAADQAuP/APgB.4/8BngHj/wDbAAYAAG8AKQABbwDnAAHVALIAAJsBfQAA/AF9AAF+An0AAAoD1gAACgMnAQEKA3IBAKUCwgEA+gHnAQG6AfYBAQ8BGgIAdwCvAgB3ADEDAXcAzwMAVwF7BAAlAnsEAYsCewQAPwNdBAB0AAAAIwMB.ABQAdwGeBQF3AWAEAfICYAQB8gLRAwF3AdEDAXcBcQEBdwHoAADCAZoAADUCmgAB8gKaAAHyAgAAATUCAAABYAEAAAC+AJ8AAL4AcQEBvgDRAwE3ANEDATcAYAQBvgBgBAG+AJ4FAXUAAAASBQIAFACuALoBAa4A.YAQBZgFgBAFmAcEBAWYBIgEA4gGDAABeAoMAAfMCgwAAoANBAQCgA+UBAaADYAQBWARgBAFYBAAAAaADAAABoAOsAAFdA0YAAKwC4/8ANwLj/wF2AeP/AK4A0wAAAQB9AnsEAXYAAAC8BAEABwA9AGAEAQABYAQB.XgK0AAG8A2AEAX8EYAQB2wIAAAHhAQAAAXcAAACLBgEADQBWAGAEAQ4BYAQB9AH2AAHZAmAEAbIDYAQBmAT2AAF9BWAEATUGYAQBEAUAAAE3BAAAAUYDlgMBVAIAAAF7AQAAAXgAAAC8BAEADABkBGAEAc8CPwIB.eQQAAAGgAwAAAVoCuAEBFAEAAAE7AAAAAe4BSgIBYABgBAE5AWAEAWIC0QIBiwNgBAF5AAAAvAQBABAAkwKY/wFFAtD+ALEBVv4ANQFW/gGiAFb+AaIA8P4BDgHw/gFaAfD+AK4BOP8A4QG+/wECAhIAAT0AYAQB.AAFgBAFeAvQAAbwDYAQBfwRgBAF6AAAAMwQBAAoAcQBgBAHbA2AEAdsDuAMBJwGTAAHbA5MAAdsDAAABWAAAAAFYAKgAAQwDzQMBcQDNAwF7AAAAFwUBACUAFwRC/wEXBLL+AdkDsv4B4AKy/gA3Akb/ADcCIwAB.NwISAQE3AqkBAMsBHQIAPQEdAgEAAR0CAQABrAIBPQGsAgHMAawCADcCHwMANwK0AwE3AqQEATcCgQUA4AIUBgDZAxQGARcEFAYBFwSFBQHTA4UFAUYDhQUA8AItBQDwAqAEAfACqAMB8AILAwCVAn0CACcCZAIB.lgJJAgDwArsBAPACHwEB8AInAAHwApr/AEYDQv8A0wNC/wF8AAAAsgIBAAQArgEdBgGuAR3+AQQBHf4BBAEdBgF9AAAAFwUBACUAAAFC/wFGAUL/AdIBQv8AJwKY/wAnAicAAScCHwEBJwK7AQCBAkkCAPACZAIB.gQJ9AgAnAgsDACcCqAMBJwKgBAEnAi4FANIBhQUARgGFBQEAAYUFAQABFAYBPwEUBgE4AhQGAN8CgQUA3wKkBAHfArQDAd8CHwMASwOsAgDZA6wCARcErAIBFwQdAgHZAx0CAUsDHQIA3wKpAQDfAhIBAd8CIwAB.3wJG/wA4ArL+AD8Bsv4BAAGy/gF+AAAAtAYBAB4A2wUxAwHbBX8CAXIFMAIAvwTsAQBeBOwBAfAD7AEAXgMnAgFTAysCAE4DLQIBRwMwAgA4AzUCAZ0CcwIAPwJzAgHnAXMCADsBJgIA2QDTAQHZAIUCAUIB1AIA.9QEZAwBWAhkDAcQCGQMAVwPdAgFhA9kCAGYD1wIBbgPUAgB8A88CARcEkQIAdQSRAgHLBJECAHQF3QIAoAAAAIsCAAChAAAANQMCAAQAAAJiAwE1AWIDATUBYAQBAAJgBAEGAAACi/4BNQGL/gE1ARoBAUoBfwIB.7AF/AgEAAhoBAaIAAAAXBQIABwCmAoMAAaYC2wMBEwLJAwBvAecCAG8BLwIBbwF2AQATApQAABsAIwQ1BAEjBIkDAdkDsgMAUQPcAwANA98DAQwDfwABUgOEAADbA64AACME1QABIwQrAAHiAw0AAFkD6v8ADAPj./wEMA8f+AaYCx/4BpgLn/wG1Afv/AKwALgEArAAvAgGsADEDALUBYwQApgJ5BAGmApgFAQwDmAUBDQN5BAFWA3UEAN8DVAQAowAAABcFAQAcAE4EtAUBTgT+BAECBCcFAHoDUAUAPQNQBQGpAlAFADUCtQQANQLh.AwE1AgoDAbwDCgMBvAN7AgE1AnsCATUCqgABYgSqAAFiBAAAAYEAAAABgQCqAAFtAaoAAW0BewIBpgB7AgGmAAoDAW0BCgMBbQH4AwFtAf0EAEMC8AUAKwPwBQFoA/AFAP8D0QUApAAAABcFAgAkAHsD4QMBSgSy.BAG8BD8EAe4DcQMBEwQ2AwA3BL8CADcEgQIBNwRCAgARBM8BAOkDlgEBugTHAAFIBFYAAXkDJQEBPgP9AADKAtcAAI0C1wABUwLXAADbAfwAAJ4BIQEBzwBSAAFeAMUAAS0BkwEBCAHRAQDjAEcCAOMAgQIB4wDB.AgAJATUDAC8BbQMBYAA7BAHTAK4EAaIB3wMB2QEGBABNAisEAI0CKwQByQIrBAA+AwcEAAwAmgODAgGaA/MCAP8CjQMAjQKNAwEdAo0DAH8B8wIAfwGDAgF/ARECABwCdQEAjQJ1AQH+AnUBAJoDEgIApQAAABcF.AQAZAI0ExwEB8ALHAQHwAgAAAScCAAABJwLHAQGHAMcBAYcAQgIBJwJCAgEnAnUCAdMBEAMBhwAQAwGHAIsDAY8BiwMBUgDVBQEQAdUFAYsCGQMBBATVBQHDBNUFAYUDiwMBjQSLAwGNBBADAUIDEAMB7gJ1AgHu.AkICAY0EQgIBpgAAALICAgAEAK4BmAEBrgGi/gEEAaL+AQQBmAEBBACuAZgFAa4BogIBBAGiAgEEAZgFAacAAAAABAIADAB7AagDATwBegMA/gAgAwD+APICAf4ApgIAiQEhAgCDApoBAcICxwEAAAMiAgAAA1AC.AQADmwIAcQIjAwAzAD0DtgUBPQMSBQHqAjkFAFsCYAUAIwJgBQHCAWAFAFYBEAUAVgHJBAFWAW8EACQC/AMBPgLtAwBMAuUDAR8DbgMAogPUAgCiA28CAaIDFQIARgOJAQDpAlQBAScDIAEAYAOzAABgA3MAAWAD.5f8AlAI9/wDnAT3/AZ4BPf8ABAFa/wCsAHf/AawAGwABAwH0/wCXAc3/ANEBzf8BNwLN/wCoAiEAAKgCbQABqALTAADLAU4BAbIBXAEB3ADUAQBcAG0CAFwA0wIBXAAuAwC5AL0DABQB7gMB2QAaBACeAIoEAJ4A.zwQBngBRBQBmAfAFAAwC8AUBVQLwBQDuAtMFAKgAAAAABAIABABeAhAGASkDEAYBKQNGBQFeAkYFAQQA1wAQBgGiARAGAaIBRgUB1wBGBQGpAAAAAAgDABgAAATNBQGYBM0FAJ8FXwUADAbyBAF5BoUEAOUGfwMA.5QblAgHlBk0CAHkGSAEADAbbAAGfBW4AAJgEAAAAAAQAAAFoAwAAAGECbgAA9AHbAAGHAUgBABsBTQIAGwHlAgEbAX8DAIcBhQQA9AHyBAFhAl8FAGgDzQUAGAAABGYFAX0DZgUAmwIIBQA9AqoEAd8BTAQAfwFn.AwB/AeUCAX8BZAIA3wGBAQA9AiMBAZsCxQAAfQNmAAAABGYAAYQEZgAAZwXFAADFBSMBASIGgAEAfwZiAgB/BuUCAX8GagMAIQZNBADFBaoEAWcFCAUAhARmBQAaACsFcQQBKwXwAwHpBBEEAGcEMQQAJQQxBAGQ.AzEEAOkCggMA6QLlAgHpAkYCAJQDmAEALwSYAQFvBJgBAOkEtwEAKwXZAQErBVoBAegEPQEAXwQhAQAZBCEBAUEDIQEARgIVAgBGAuUCAUYCtgMAQQOoBAAZBKgEAWIEqAQA6gSMBACqAAAAxQMDAAQAiwBQAgE7.A1ACATsD1QEBiwDVAQEbADkDjQQBOQPNAgGkAs0CAaQCPQMBeAL+AgDoAboCAIsBugIBCwG6AgBzAEEDAHMAsgMBcwA5BAAyAcMEAO4BwwQBpALDBAGkAscEAaQCIgUALwJ9BQC6AX0FAXwBfQUA9ABbBQCwADkF.AbAAuAUB+QDUBQCKAfAFAM8B8AUBhgLwBQA5A0AFAAsAJQJQBAGEAVAEAAYBDQQABgG+AwEGAX4DAGgBMQMAugExAwEiAjEDAKQCwQMApAIzBAGkAlAEAasAAADlBAIABwAlBCMEASUEZAMB+AJYAgElBEwBASUE.jQABUAIvAgFQAoECAQcAcwIjBAFzAmQDAUYBWAIBcwJMAQFzAo0AAZ4ALwIBngCBAgGsAAAAtAYBAAYA2QBeAwHbBV4DAdsFHwEBMwUfAQEzBbQCAdkAtAIBrQAAAOMCAQAEAGQAgwIBfwKDAgF/At8BAWQA3wEB.rgAAAAAIBAAYAAAEZgUBfQNmBQCbAggFAD0CqgQB3wFMBAB/AWcDAH8B5QIBfwFkAgDfAYEBAD0CIwEBmwLFAAB9A2YAAAAEZgABhARmAABnBcUAAMUFIwEBIgaAAQB/BmICAH8G5QIBfwZqAwAhBk0EAMUFqgQB.ZwUIBQCEBGYFABgAAATNBQGYBM0FAJ8FXwUADAbyBAF5BoUEAOUGfwMA5QblAgHlBk0CAHkGSAEADAbbAAGfBW4AAJgEAAAAAAQAAAFoAwAAAGECbgAA9AHbAAGHAUgBABsBTQIAGwHlAgEbAX8DAIcBhQQA9AHy.BAFhAl8FAGgDzQUACQDlAy8EAWoDLwQBagMbAwHlAxsDAVMEGwMAqgRZAwCqBKQDAaoE8AMAUgQvBAAUAOwDlgQBnASWBABKBR8EAEoFpgMBSgVQAwDhBOACAIEEzwIBmQTHAgDcBHoCAAoFMQIBkwVSAQHnBFIB.AWYEIwIBKwSDAgDiA7YCAKwDtgIBagO2AgFqA1IBAc8CUgEBzwKWBAGvAAAAAAQBAAQA1QD2BQErA/YFASsDYgUB1QBiBQGwAAAAAAQCAAwAAAJvBQGwAW8FAEIBAAUAQgGwBAFCAWEEALAB9AMAAAL0AwFQAvQD.AL4CYQQAvgKwBAG+Av8EAE8CbwUADwAAAvAFAUAC8AUAtgK/BQDhApEFAQ8DZAUAPQPyBAA9A7AEAT0DLAQAhAJ1AwD+AXUDAXcBdQMAwwApBADDALAEAcMANgUAewHwBQCxAAAAtAYCAAwArgMEBQGuA4EDAdsF.gQMB2wXXAgGuA9cCAa4DVAEBBgNUAQEGA9cCAdkA1wIB2QCBAwEGA4EDAQYDBAUBBADZAKoAAdsFqgAB2wUAAAHZAAAAAbIAAAA1AwEAGQAMAQ4DAbQCDgMBtAKcAgFeAJwCAV4ACgMBgAApAwC/AGEDARcCkgQA.FwLwBAEXAjIFAK8BgwUAWgGDBQEmAYMFAKwAYAUAZAA9BQFkALgFAbEA1AUANgHwBQBvAfAFAQAC8AUArgJsBQCuAgAFAa4CdQQAYwFZAwErASkDALMAAAA1AwEAKQAMAmAEAWgCTgQAzQLhAwDNAo8DAc0CEwMA.DwKNAgBeAY0CASUBjQIAqACiAgBiALYCAWIALwMBlgAUAwANAfoCAFAB+gIBvQH6AgA1AkkDADUCjwMBNQLZAwDGASUEAFoBJQQBBAElBAEEAZEEAWIBkQQBwAGRBAAhAtAEACECDAUBIQJGBQC9AYMFAF4BgwUB.NgGDBQDQAHEFAH8AWgUBfwDNBQHIAN4FAEgB8AUAfwHwBQEPAvAFALgCegUAuAIXBQG4AtIEAF4CcgQAtAAAAAAEAQAEAIsCZgYBUgNmBgEMAu4EAXMB7gQBtQAAABcFAQAhAK4AVv4BrgBgBAFmAWAEAWYBqAEB.ZgEXAQDwAYMAAHcCgwABCwODAACgAysBAKAD0wEBoANgBAFYBGAEAVgEAgEBWATGAAB7BI0AAKAEjQABqQSNAADJBJgAAOUEpAAB5QQQAAG8BPn/AHME4/8AUATj/wELBOP/ALkDMQAAqgOBAAF4AzIAAOcC4/8A.hQLj/wEfAuP/AJABMQAAZgF/AAFmAVb+AbYAAAAXBQEADgB5AtUFATkE1QUBOQQ7/wGsAzv/AawDWgUB7gJaBQHuAjv/AWACO/8BYAKJAgGJAZoCAJ4AdwMAngAvBAGeAO0EAKIB1QUAtwAAAIsCAQAEANsARgMB.rgFGAwGuAUgCAdsASAIBuAAAAAAEAQAUAFQCAAABiwLC/wDBAln/AMECKf8BwQLQ/gBJAnX+ANMBdf4BpQF1/gBOAYH+ACMBjf4BIwEQ/wFFAf/+AI8B8P4AvgHw/gH5AfD+ADUCIP8ANQJO/wE1Amz/AAoCw/8A.3QEAAAG5AAAANQMBAAsAnAAKAwFoAQoDAWgBbQUBiQBEBQGJALgFAW8B3wUB+AHfBQH4AQoDAcUCCgMBxQKcAgGcAJwCAboAAADFAwMABACLAFACATsDUAIBOwPVAQGLANUBAQwA4wHwBQGWAvAFAGQDEwUAZANU.BAFkA5UDAJYCugIA4wG6AgEwAboCAGAAlgMAYABUBAFgABMFADAB8AUADADjAX0FAXoBfQUA/ADcBAD8AFQEAfwAzwMAewEvAwDjAS8DAUwCLwMAyQLPAwDJAlQEAckC3QQATQJ9BQC7AAAA5QQCAAcAwQAjBAGW.AoECAZYCLwIBwQCNAAHBAEwBAe4BWAIBwQBkAwEHAHMCIwQBSASBAgFIBC8CAXMCjQABcwJMAQGgA1gCAXMCZAMBvAAAAMEHBAALAJwACgMBaAEKAwFoAW0FAYkARAUBiQC4BQFvAd8FAfgB3wUB+AEKAwHFAgoD.AcUCnAIBnACcAgEDAGgGygIBMwUnAQFoBicBAQsAUgZDAwH4BkMDAfgGJwEBfwcnAQF/B7oAAfgGugAB+AYAAAFoBgAAAWgGugABygS6AAHKBDMBAQQAYgXwBQECBvAFAV4C4/8BvgHj/wG9AAAAwQcDAAsAnAAK.AwFoAQoDAWgBbQUBiQBEBQGJALgFAW8B3wUB+AHfBQH4AQoDAcUCCgMBxQKcAgGcAJwCARkAlwVyAAE/B3IAAT8HAAAB6QQAAAHpBG4AAQsFjQAASgXFAAGiBvYBAKIGVAIBogaWAgA6BucCAOUF5wIBsQXnAgA3.BcQCAO8EoQIB7wQcAwE8BTgDAMEFVAMA+gVUAwGLBlQDADkH0AIAOQdkAgE5B9kBAO4FvQABtgWNAAAEAGIF8AUBAgbwBQFeAuP/Ab4B4/8BvgAAAMEHBAApAAwCYAQBaAJOBADNAuEDAM0CjwMBzQITAwAPAo0C.AF4BjQIBJQGNAgCoAKICAGIAtgIBYgAvAwGWABQDAA0B+gIAUAH6AgG9AfoCADUCSQMANQKPAwE1AtkDAMYBJQQAWgElBAEEASUEAQQBkQQBYgGRBAHAAZEEACEC0AQAIQIMBQEhAkYFAL0BgwUAXgGDBQE2AYMF.ANAAcQUAfwBaBQF/AM0FAcgA3gUASAHwBQB/AfAFAQ8C8AUAuAJ6BQC4AhcFAbgC0gQAXgJyBAADAGgGygIBMwUnAQFoBicBAQsAUgZDAwH4BkMDAfgGJwEBfwcnAQF/B7oAAfgGugAB+AYAAAFoBgAAAWgGugAB.ygS6AAHKBDMBAQQAYgXwBQECBvAFAV4C4/8BvgHj/wG/AAAAPwQCACEA9AHPAgGyAs8CAbICMwIBsgLOAQB7AkwBACEC9QABxwGdAAGNAWgAAFoBCgAAWgHZ/wFaAYD/AN0BEv8ASgIS/wGYAhL/AEwDWP8ArAOb./wGsA9/+AU4Dpv4AjgJu/gAnAm7+AW8Bbv4AjwAw/wCPAM//AY8AGwAA2ACkAAAxAfoAAYkBUAEBuQF/AQDfAbQBAOcBzQEB7gHiAQD0AR4CAPQBVAIBBAC4AmIDAe4BYgMB7gFgBAG4AmAEAcAAAAB5BQMAAwC8.Ag4FAaoBJwIBzwMnAgEIAEoC1QUBLwPVBQFoBQAAAZYEAAABDgR/AQFtAX8BAeUAAAABEAAAAAEEAIMCawcBRwNjBgGuAmMGAcgBawcBwQAAAHkFAwADALwCDgUBqgEnAgHPAycCAQgASgLVBQEvA9UFAWgFAAAB.lgQAAAEOBH8BAW0BfwEB5QAAAAEQAAAAAQQA8wJrBwGsA2sHAcgCYwYBLwJjBgHCAAAAeQUDAAMAvAIOBQGqAScCAc8DJwIBCABKAtUFAS8D1QUBaAUAAAGWBAAAAQ4EfwEBbQF/AQHlAAAAARAAAAABBwBeAm0H.ARoDbQcB7QNjBgFiA2MGAbwCFQcBFgJjBgGLAWMGAcMAAAB5BQMAAwC8Ag4FAaoBJwIBzwMnAgEIAEoC1QUBLwPVBQFoBQAAAZYEAAABDgR/AQFtAX8BAeUAAAABEAAAAAEeALgCrgYBfwLPBgFmAt0GAEcC6AYA.OwLoBgEXAugGAO8BtgYA7wGJBgHvAYMGAXIBgwYBcgHoBgDZAV4HAC8CXgcBUwJeBwCQAk4HAMACMwcB+QIVBwEQAwgHADID/AYAQQP8BgFhA/wGAIkDLwcAiQNYBwGJA14HAQYEXgcBBAT6BgCdA4MGAEkDgwYB.JwODBgDsApMGAMQAAAB5BQQAAwC8Ag4FAaoBJwIBzwMnAgEIAEoC1QUBLwPVBQFoBQAAAZYEAAABDgR/AQFtAX8BAeUAAAABEAAAAAEEABoDTgcB5QNOBwHlA4MGARoDgwYBBACTAU4HAV4CTgcBXgKDBgGTAYMG.AcUAAAB5BQMADABUA1oGAVQDmQYA+wLyBgC8AvIGAXwC8gYAJQKbBgAlAloGASUCGwYAfQLDBQC8AsMFAfsCwwUAVAMbBgADALwCDgUBrAEnAgHNAycCARMAJQJ1BQHoAZ4FAKoBEQYAqgFaBgGqAc0GAEkCbQcA.vAJtBwEuA20HAM8DzAYAzwNaBgHPAxQGAJADngUAVAN1BQFoBQAAAZYEAAABDgR/AQFtAX8BAeUAAAABEAAAAAHGAAAAywcCABAANQfVBQE1BysFAVAEKwUBUARxAwEXB3EDARcHxwIBUATHAgFQBKoAAUgHqgAB.SAcAAAGFAwAAAYUDfwEBdQF/AQHVAAAAAQgAAAABeQLVBQEEAAQDNwUBugEnAgGFAycCAYUDNwUBxwAAAJYFAgAaACcFYgUBJwWNBAHBBOwEANoDSgUAWANKBQFYAkoFAEgBEQQASAHpAgFIAcIBAFgCiQAAWAOJ.AAHaA4kAAMEE5wAAJwVGAQEnBXMAAb0EKwAA0APj/wBMA+P/AfkB4/8AcwCCAQBzAOkCAXMAUQQA+QHwBQBMA/AFAdID8AUAvwSpBQAUAIEDAAABuAPC/wDuA1n/AO4DKf8B7gPQ/gB2A3X+AAADdf4B0gJ1/gB7.AoH+AFACjf4BUAIQ/wFyAv/+ALwC8P4A6wLw/gEmA/D+AGIDIP8AYgNO/wFiA2z/ADcDw/8ACgMAAAHIAAAADgUCAAwAyQDVBQF5BNUFAXkEKwUBkwErBQGTAXEDAVoEcQMBWgTHAgGTAccCAZMBqgABiwSqAAGL.BAAAAckAAAABBABlAmsHASkDYwYBkAJjBgGqAWsHAckAAAAOBQIADADJANUFAXkE1QUBeQQrBQGTASsFAZMBcQMBWgRxAwFaBMcCAZMBxwIBkwGqAAGLBKoAAYsEAAAByQAAAAEEANUCawcBjgNrBwGqAmMGAREC.YwYBygAAAA4FAgAMAMkA1QUBeQTVBQF5BCsFAZMBKwUBkwFxAwFaBHEDAVoExwIBkwHHAgGTAaoAAYsEqgABiwQAAAHJAAAAAQcAQAJtBwH8Am0HAc8DYwYBRANjBgGeAhUHAfgBYwYBbQFjBgHLAAAADgUDAAwA.yQDVBQF5BNUFAXkEKwUBkwErBQGTAXEDAVoEcQMBWgTHAgGTAccCAZMBqgABiwSqAAGLBAAAAckAAAABBAD8Ak4HAccDTgcBxwODBgH8AoMGAQQAdQFOBwFAAk4HAUACgwYBdQGDBgHMAAAAXAICAAQAyQDVBQGT.AdUFAZMBAAAByQAAAAEEAPYAawcBugFjBgEhAWMGATsAawcBzQAAAFwCAgAEAMkA1QUBkwHVBQGTAQAAAckAAAABBABmAWsHAR8CawcBOwFjBgGiAGMGAc4AAABcAgIABADJANUFAZMB1QUBkwEAAAHJAAAAAQcA.0QBtBwGNAW0HAWACYwYB1QFjBgEvARUHAYkAYwYB/v9jBgHPAAAAXAIDAAQAyQDVBQGTAdUFAZMBAAAByQAAAAEEAI0BTgcBWAJOBwFYAoMGAY0BgwYBBAAGAE4HAdEATgcB0QCDBgEGAIMGAdAAAAAzBgIADQDT.ANUFAXMC1QUBJATVBQC6BWwEALoF7AIBugVqAQAjBAAAAHMCAAAB0wAAAAHTALwCAQoAvAIBCgBMAwHTAEwDAQ0AngEvBQGeAUwDAe4CTAMB7gK8AgGeAbwCAZ4BpgABkQKmAAHGA6YAAOUEvgEA5QTsAgHlBBgE.AMYDLwUAkQIvBQHRAAAA/AUCAAoAyQDVBQHZAdUFAW8E9AABbwTVBQEzBdUFATMFAAABIwQAAAGNAeEEAY0BAAAByQAAAAEeAPoCrgYBwQLPBgGoAt0GAIkC6AYAfQLoBgFZAugGADECtgYAMQKJBgExAoMGAbQB.gwYBtAHoBgAbAl4HAHECXgcBlQJeBwDSAk4HAAIDMwcBOwMVBwFSAwgHAHQD/AYAgwP8BgGjA/wGAMsDLwcAywNYBwHLA14HAUgEXgcBRgT6BgDfA4MGAIsDgwYBaQODBgAuA5MGANIAAABMBgMADAAnA0wFAUsC.TAUASAEEBABIAekCAUgBzwEASwKHAAAnA4cAAQMEhwAABAXPAQAEBekCAQQFBAQAAwRMBQAMACcD8AUBYQTwBQDZBUsEANkF6QIB2QWIAQBhBOP/ACcD4/8B7AHj/wBzAIcBAHMA6QIBcwBLBADsAfAFAAQA7gJr.BwGyA2MGARkDYwYBMwJrBwHTAAAATAYDAAwAJwNMBQFLAkwFAEgBBAQASAHpAgFIAc8BAEsChwAAJwOHAAEDBIcAAAQFzwEABAXpAgEEBQQEAAMETAUADAAnA/AFAWEE8AUA2QVLBADZBekCAdkFiAEAYQTj/wAn.A+P/AewB4/8AcwCHAQBzAOkCAXMASwQA7AHwBQAEAF4DawcBFwRrBwEzA2MGAZoCYwYB1AAAAEwGAwAMACcDTAUBSwJMBQBIAQQEAEgB6QIBSAHPAQBLAocAACcDhwABAwSHAAAEBc8BAAQF6QIBBAUEBAADBEwF.AAwAJwPwBQFhBPAFANkFSwQA2QXpAgHZBYgBAGEE4/8AJwPj/wHsAeP/AHMAhwEAcwDpAgFzAEsEAOwB8AUABwDJAm0HAYUDbQcBWARjBgHNA2MGAScDFQcBgQJjBgH2AWMGAdUAAABMBgMADAAnA0wFAUsCTAUA.SAEEBABIAekCAUgBzwEASwKHAAAnA4cAAQMEhwAABAXPAQAEBekCAQQFBAQAAwRMBQAMACcD8AUBYQTwBQDZBUsEANkF6QIB2QWIAQBhBOP/ACcD4/8B7AHj/wBzAIcBAHMA6QIBcwBLBADsAfAFAB4AIwOuBgHq.As8GAdEC3QYAsgLoBgCmAugGAYIC6AYAWgK2BgBaAokGAVoCgwYB3QGDBgHdAegGAEQCXgcAmgJeBwG+Al4HAPsCTgcAKwMzBwFkAxUHAXsDCAcAnQP8BgCsA/wGAcwD/AYA9AMvBwD0A1gHAfQDXgcBcQReBwFv.BPoGAAgEgwYAtAODBgGSA4MGAFcDkwYA1gAAAEwGBAAMACcDTAUBSwJMBQBIAQQEAEgB6QIBSAHPAQBLAocAACcDhwABAwSHAAAEBc8BAAQF6QIBBAUEBAADBEwFAAwAJwPwBQFhBPAFANkFSwQA2QXpAgHZBYgB.AGEE4/8AJwPj/wHsAeP/AHMAhwEAcwDpAgFzAEsEAOwB8AUABACFA04HAVAETgcBUASDBgGFA4MGAQQA/gFOBwHJAk4HAckCgwYB/gGDBgHXAAAAtAYBAAwAnAVMBAHTA4ECAZwFuAABJQU/AAFaAwoCAY8BPwAB.GQG4AAHhAoECARkBTAQBjwHFBAFaA/oCASUFxQQB2AAAAEwGAwAKALYEWAQB6QEKAQEnAsoAAMgChwAAJwOHAAEDBIcAAAQFzwEABAXpAgEEBVkDAN0EEQQACgBkBMkEAScECQUAhgNMBQAnA0wFAUsCTAUASAEE.BABIAekCAUgBeQIAbwG9AQCWAXkBARgAEAHbAAHCAEEBAHMASQIAcwDpAgFzAEsEAOwB8AUAJwPwBQGpA/AFAIYEowUA3QRYBQF/BRcGAeUFvgUBOwX4BAGJBZEEANkFhwMA2QXpAgHZBYgBAGEE4/8AJwPj/wGn.AuP/AMoBLgAAbwF5AAHNALr/AWYAEgAB2QAAANsFAgASALIA1QUBfQHVBQF9AUoCAX0BWgEAKwKHAADuAocAAbADhwAAXgRaAQBeBEoCAV4E1QUBKQXVBQEpBTECASkFDQEACATj/wDuAuP/AdMB4/8AsgANAQCy.ADECAQQAtQJrBwF5A2MGAeACYwYB+gFrBwHaAAAA2wUCABIAsgDVBQF9AdUFAX0BSgIBfQFaAQArAocAAO4ChwABsAOHAABeBFoBAF4ESgIBXgTVBQEpBdUFASkFMQIBKQUNAQAIBOP/AO4C4/8B0wHj/wCyAA0B.ALIAMQIBBAAlA2sHAd4DawcB+gJjBgFhAmMGAdsAAADbBQIAEgCyANUFAX0B1QUBfQFKAgF9AVoBACsChwAA7gKHAAGwA4cAAF4EWgEAXgRKAgFeBNUFASkF1QUBKQUxAgEpBQ0BAAgE4/8A7gLj/wHTAeP/ALIA.DQEAsgAxAgEHAJACbQcBTANtBwEfBGMGAZQDYwYB7gIVBwFIAmMGAb0BYwYB3AAAANsFAwASALIA1QUBfQHVBQF9AUoCAX0BWgEAKwKHAADuAocAAbADhwAAXgRaAQBeBEoCAV4E1QUBKQXVBQEpBTECASkFDQEA.CATj/wDuAuP/AdMB4/8AsgANAQCyADECAQQATANOBwEXBE4HARcEgwYBTAODBgEEAMUBTgcBkAJOBwGQAoMGAcUBgwYB3QAAAOMEAgAJAPz/1QUB1QDVBQFzAm8DAQ4E1QUB5wTVBQHXAscCAdcCAAABDAIAAAEM.AscCAQQAqgJrBwFjA2sHAX8CYwYB5gFjBgHeAAAA1wQCAA0AyQDVBQGTAdUFAZMBzQQBkQLNBAGMA80EAI0E7AMAjQQQAwGNBDQCAIwDUgEAkQJSAQGTAVIBAZMBAAAByQAAAAEJAJMBJwQBkwH4AQGRAvgBAR4D.+AEAuAOKAgC4AxADAbgDlgMAHwMnBACRAicEAd8AAAAKBQEAMAC6AHEEAboAOQUAqQEUBgCDAhQGAVMDFAYALgQsBQAxBEwEAZoDRAQA8gLRAwDyAnEDAfICQgMALAPxAgBtA8cCAaYDogIBTAQ4AgCsBKoBAKwE.RgEBrASaAADLA+P/APgC4/8BuALj/wAwAvz/AOcBFAAB5wG4AAE3ApoAAMMCfQAABAN9AAF4A30AAPAD3AAA8AM3AQHwA3YBALUDygEAUAMIAgH0Aj8CAZQCegIAPQIBAwA9AlwDAT0C2wMA5AKHBAB7A6QEAXMD.CwUA8AJ7BQB/AnsFAf0BewUAdQHwBAB1AW0EAXUBAAABugAAAAHgAAAA5wQDAAsAvgIzAgHfATMCADMBzQEAMwFSAQEzAfAAALQBfQAAIwJ9AAG8An0AAHUDVgEAdQMKAgF1AzMCARsALQR/AgEtBAAAAXUDAAAB.dQOqAAE2A0QAAHoC4/8A8gHj/wFGAeP/AHsApAAAewBGAQF7AAMCAHgBwwIAcwLDAgF1A8MCAXUD1QIBdQNUAwDOAt8DADcC3wMB1wHfAwAhAbEDAM0AgwMBzQAtBAEyAVQEAPABewQASgJ7BAE9A3sEAC0EfwMA.BADBAWYGAdsC8AQBQgLwBAH8AGYGAeEAAADnBAMACwC+AjMCAd8BMwIAMwHNAQAzAVIBATMB8AAAtAF9AAAjAn0AAbwCfQAAdQNWAQB1AwoCAXUDMwIBGwAtBH8CAS0EAAABdQMAAAF1A6oAATYDRAAAegLj/wDy.AeP/AUYB4/8AewCkAAB7AEYBAXsAAwIAeAHDAgBzAsMCAXUDwwIBdQPVAgF1A1QDAM4C3wMANwLfAwHXAd8DACEBsQMAzQCDAwHNAC0EATIBVAQA8AF7BABKAnsEAT0DewQALQR/AwAEAN0CZgYBpANmBgFeAu4E.AcUB7gQB4gAAAOcEAwALAL4CMwIB3wEzAgAzAc0BADMBUgEBMwHwAAC0AX0AACMCfQABvAJ9AAB1A1YBAHUDCgIBdQMzAgEbAC0EfwIBLQQAAAF1AwAAAXUDqgABNgNEAAB6AuP/APIB4/8BRgHj/wB7AKQAAHsA.RgEBewADAgB4AcMCAHMCwwIBdQPDAgF1A9UCAXUDVAMAzgLfAwA3At8DAdcB3wMAIQGxAwDNAIMDAc0ALQQBMgFUBADwAXsEAEoCewQBPQN7BAAtBH8DAAcACAJmBgGcAmYGAZED7gQBBgPuBAFSAuMFAZ4B7gQB.EwHuBAHjAAAA5wQDAAsAvgIzAgHfATMCADMBzQEAMwFSAQEzAfAAALQBfQAAIwJ9AAG8An0AAHUDVgEAdQMKAgF1AzMCARsALQR/AgEtBAAAAXUDAAABdQOqAAE2A0QAAHoC4/8A8gHj/wFGAeP/AHsApAAAewBG.AQF7AAMCAHgBwwIAcwLDAgF1A8MCAXUD1QIBdQNUAwDOAt8DADcC3wMB1wHfAwAhAbEDAM0AgwMBzQAtBAEyAVQEAPABewQASgJ7BAE9A3sEAC0EfwMAHABOAloFARUCkQUB/wGlBQDeAbgFANEBuAUBqwG4BQCH.AW8FAIUBHQUBCAEdBQEKAaQFAHABNwYAywE3BgHxATcGADECGwYAVgL6BQGPAsMFAaUCrwUAxgKcBQDTApwFAfkCnAUAHQPlBQAfAzcGAZwDNwYBmgOwBQA0Ax0FANkCHQUBswIdBQBzAjkFAOQAAADnBAQACwC+.AjMCAd8BMwIAMwHNAQAzAVIBATMB8AAAtAF9AAAjAn0AAbwCfQAAdQNWAQB1AwoCAXUDMwIBGwAtBH8CAS0EAAABdQMAAAF1A6oAATYDRAAAegLj/wDyAeP/AUYB4/8AewCkAAB7AEYBAXsAAwIAeAHDAgBzAsMC.AXUDwwIBdQPVAgF1A1QDAM4C3wMANwLfAwHXAd8DACEBsQMAzQCDAwHNAC0EATIBVAQA8AF7BABKAnsEAT0DewQALQR/AwAEALACEAYBewMQBgF7A0YFAbACRgUBBAApARAGAfQBEAYB9AFGBQEpAUYFAeUAAADn.BAQACwC+AjMCAd8BMwIAMwHNAQAzAVIBATMB8AAAtAF9AAAjAn0AAbwCfQAAdQNWAQB1AwoCAXUDMwIBGwAtBH8CAS0EAAABdQMAAAF1A6oAATYDRAAAegLj/wDyAeP/AUYB4/8AewCkAAB7AEYBAXsAAwIAeAHD.AgBzAsMCAXUDwwIBdQPVAgF1A1QDAM4C3wMANwLfAwHXAd8DACEBsQMAzQCDAwHNAC0EATIBVAQA8AF7BABKAnsEAT0DewQALQR/AwAMAOoC9AUB6gIzBgCSAosGAFICiwYBEQKLBgC6ATQGALoB9AUBugGzBQAR.AlwFAFICXAUBkgJcBQDqArQFAAwAZAP0BQFkA4EFAMUC4QQAUgLhBAHfAeEEAEABgQUAQAH0BQFAAWcGAN8BBgcAUgIGBwHFAgYHAGQDZwYA5gAAANsHAwAHALYGlAIBtQYrAwAQBt8DAIcF3wMB7gTfAwA1BDED.ACcEkwIBLQDjA8MDAS0EHQQAAQV7BACFBXsEAWcGewQAbwdYAwBvB14CAW8HBAIBIQQEAgEtBEUBAPkEfQAAsAV9AAEYBn0AAOAGsgAARAfnAAFEBzkAAeAGDwAAEAbj/wCmBeP/Af8E4/8ABwRcAAC6A9MAAXED.WwAAmQLj/wAKAuP/AU0B4/8AewCeAAB7AEYBAXsAAwIAeAHDAgBzAsMCAXUDwwIBdQPVAgF1A1QDAM4C3wMANwLfAwHXAd8DACEBsQMAzQCDAwHNAC0EATIBVAQA8AF7BABKAnsEAdgCewQArQMbBAALAL4CMwIB.3wEzAgAzAc0BADMBUgEBMwHwAAC0AX0AACMCfQABvAJ9AAB1A1YBAHUDCgIBdQMzAgHnAAAAZgQCABoA5wM1BAHnA4kDAZkDtAMA/ALfAwCsAt8DAfkB3wMAMwH8AgAzAS8CATMBYgEA+QF/AACsAn8AAfwCfwAA.mQOqAADnA9UAAecDKwABmgMHAAD1AuP/AJgC4/8BmwHj/wBxACEBAHEALwIBcQBBAwCeAXsEAKQCewQB+QJ7BACbA1gEABQA4wIAAAEaA8L/AFADWf8AUAMp/wFQA9D+ANgCdf4AYgJ1/gE0AnX+AN0Bgf4AsgGN./gGyARD/AdQB//4AHgLw/gBNAvD+AYgC8P4AxAIg/wDEAk7/AcQCbP8AmQLD/wBsAgAAAegAAADsBAMAFQB/BF4CAX8EBAIBMQEEAgE9AUYBAAoCfwAAwQJ/AAErA38AAPIDswAAVATnAAFUBDkAAfEDDwAAIQPj./wC2AuP/AaoB4/8AcQAbAQBxACUCAXEAOAMAmgF7BACWAnsEAXgDewQAfwRYAwAHAMcDlAIBxQMrAwAgA98DAJgC3wMB/gHfAwBFATEDADcBkwIBBAD6AWYGARQD8AQBewLwBAE1AWYGAekAAADsBAMAFQB/BF4C.AX8EBAIBMQEEAgE9AUYBAAoCfwAAwQJ/AAErA38AAPIDswAAVATnAAFUBDkAAfEDDwAAIQPj/wC2AuP/AaoB4/8AcQAbAQBxACUCAXEAOAMAmgF7BACWAnsEAXgDewQAfwRYAwAHAMcDlAIBxQMrAwAgA98DAJgC.3wMB/gHfAwBFATEDADcBkwIBBAAWA2YGAd0DZgYBlwLuBAH+Ae4EAeoAAADsBAMAFQB/BF4CAX8EBAIBMQEEAgE9AUYBAAoCfwAAwQJ/AAErA38AAPIDswAAVATnAAFUBDkAAfEDDwAAIQPj/wC2AuP/AaoB4/8A.cQAbAQBxACUCAXEAOAMAmgF7BACWAnsEAXgDewQAfwRYAwAHAMcDlAIBxQMrAwAgA98DAJgC3wMB/gHfAwBFATEDADcBkwIBBwBBAmYGAdUCZgYBygPuBAE/A+4EAYsC4wUB1wHuBAFMAe4EAesAAADsBAQAFQB/.BF4CAX8EBAIBMQEEAgE9AUYBAAoCfwAAwQJ/AAErA38AAPIDswAAVATnAAFUBDkAAfEDDwAAIQPj/wC2AuP/AaoB4/8AcQAbAQBxACUCAXEAOAMAmgF7BACWAnsEAXgDewQAfwRYAwAHAMcDlAIBxQMrAwAgA98D.AJgC3wMB/gHfAwBFATEDADcBkwIBBADpAhAGAbQDEAYBtANGBQHpAkYFAQQAYgEQBgEtAhAGAS0CRgUBYgFGBQHsAAAAOQIDAAQAjABmBgGmAfAEAQ0B8AQBx/9mBgEEAMEAYAQBeQFgBAF5AQAAAcEAAAABAQAd.AXsEAe0AAAA5AgMABACoAWYGAW8CZgYBKQHuBAGQAO4EAQQAwQBgBAF5AWAEAXkBAAABwQAAAAEBAB0BewQB7gAAADkCAwAEAMEAYAQBeQFgBAF5AQAAAcEAAAABAQAdAXsEAQcA0wBmBgFnAWYGAVwC7gQB0QHu.BAEdAeMFAWkA7gQB3v/uBAHvAAAAOQIEAAQAwQBgBAF5AWAEAXkBAAABwQAAAAEBAB0BewQBBAB7ARAGAUYCEAYBRgJGBQF7AUYFAQQA9P8QBgG/ABAGAb8ARgUB9P9GBQHwAAAA5QQCAA8ARgOTAwEUA6QDALwC.tAMAkwK0AwHsAbQDADMB3AIAMwEZAgEzAV0BAOEBfwAAcwJ/AAEEA38AALIDXQEAsgMZAgGyA5MCAHwDTwMAGgCFA3UEAQME5gMAdQTGAgB1BBkCAXUEGgEAWQPj/wBzAuP/AYwB4/8AcQAaAQBxABkCAXEAEwMA.hQFKBABiAkoEAXQCSgQAqAJFBADSAkAEATMC9AQB9ACJBAHTAOwEAewBSAUBNwEUBgEbAhQGAZoCgwUB5wPyBQEIBJEFAeECLwUB8QAAABIFAgAUAGQEpAIBZAQAAAGsAwAAAawDngIBrAM9AwAwA9sDALQC2wMB.HwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAYAQBcwFgBAFzAbIDAbUBFwQAaAJ7BADdAnsEAZ4DewQAZASMAwAcAJQCWgUBWwKRBQFFAqUFACQCuAUAFwK4BQHxAbgFAM0BbwUAywEdBQFOAR0FAVABpAUAtgE3.BgARAjcGATcCNwYAdwIbBgCcAvoFAdUCwwUB6wKvBQAMA5wFABkDnAUBPwOcBQBjA+UFAGUDNwYB4gM3BgHgA7AFAHoDHQUAHwMdBQH5Ah0FALkCOQUA8gAAAOUEAwAMAHMC3wMB3wHfAwAzAfgCADMBLwIBMwFm.AQDeAX8AAHMCfwABBgN/AACyA2cBALIDLwIBsgP2AgAGA98DAAwAcwJ7BAFjA3sEAHUEQwMAdQQvAgF1BBwBAGMD4/8AcwLj/wGCAeP/AHEAHAEAcQAvAgFxAEMDAIIBewQABADiAWYGAfwC8AQBYwLwBAEdAWYG.AfMAAADlBAMADABzAt8DAd8B3wMAMwH4AgAzAS8CATMBZgEA3gF/AABzAn8AAQYDfwAAsgNnAQCyAy8CAbID9gIABgPfAwAMAHMCewQBYwN7BAB1BEMDAHUELwIBdQQcAQBjA+P/AHMC4/8BggHj/wBxABwBAHEA.LwIBcQBDAwCCAXsEAAQA/gJmBgHFA2YGAX8C7gQB5gHuBAH0AAAA5QQDAAwAcwLfAwHfAd8DADMB+AIAMwEvAgEzAWYBAN4BfwAAcwJ/AAEGA38AALIDZwEAsgMvAgGyA/YCAAYD3wMADABzAnsEAWMDewQAdQRD.AwB1BC8CAXUEHAEAYwPj/wBzAuP/AYIB4/8AcQAcAQBxAC8CAXEAQwMAggF7BAAHACkCZgYBvQJmBgGyA+4EAScD7gQBcwLjBQG/Ae4EATQB7gQB9QAAAOUEAwAMAHMC3wMB3wHfAwAzAfgCADMBLwIBMwFmAQDe.AX8AAHMCfwABBgN/AACyA2cBALIDLwIBsgP2AgAGA98DAAwAcwJ7BAFjA3sEAHUEQwMAdQQvAgF1BBwBAGMD4/8AcwLj/wGCAeP/AHEAHAEAcQAvAgFxAEMDAIIBewQAHABvAloFATYCkQUBIAKlBQD/AbgFAPIB.uAUBzAG4BQCoAW8FAKYBHQUBKQEdBQErAaQFAJEBNwYA7AE3BgESAjcGAFICGwYAdwL6BQGwAsMFAcYCrwUA5wKcBQD0ApwFARoDnAUAPgPlBQBAAzcGAb0DNwYBuwOwBQBVAx0FAPoCHQUB1AIdBQCUAjkFAPYA.AADlBAQADABzAt8DAd8B3wMAMwH4AgAzAS8CATMBZgEA3gF/AABzAn8AAQYDfwAAsgNnAQCyAy8CAbID9gIABgPfAwAMAHMCewQBYwN7BAB1BEMDAHUELwIBdQQcAQBjA+P/AHMC4/8BggHj/wBxABwBAHEALwIB.cQBDAwCCAXsEAAQA0QIQBgGcAxAGAZwDRgUB0QJGBQEEAEoBEAYBFQIQBgEVAkYFAUoBRgUB9wAAALQGAwAEAN8CbwQB1QNvBAHVA3kDAd8CeQMBBADfAosBAdUDiwEB1QOWAAHfApYAAQQA2QDXAgHbBdcCAdsF.LQIB2QAtAgH4AAAA5QQDAAoAiQMhAwGiAdEAAcsBpwAAMgJ/AABzAn8AAQYDfwAAsgNnAQCyAy8CAbIDfgIAngPzAgAKAEIDjQMBGAO2AwCxAt8DAHMC3wMB3AHfAwAzAfQCADMBIQIBMwHZAQBGAWsBAFoBPQEB.GADdAKYAAacA8wAAcQC4AQBxAC8CAXEAQwMAggF7BABzAnsEAdACewQAbwNIBACyAxQEAT0EvAQBnARtBAEKBLoDAT8EbQMAdQSnAgB1BC8CAXUEHAEAYwPj/wBzAuP/ARMC4/8AcgEXAAAzAUoAAagAov8BSADw./wH5AAAAEgUDABQArgC6AQGuAGAEAWYBYAQBZgHBAQFmASIBAOIBgwAAXgKDAAHzAoMAAKADQQEAoAPlAQGgA2AEAVgEYAQBWAQAAAGgAwAAAaADrAABXQNGAACsAuP/ADcC4/8BdgHj/wCuANMAAAEAfQJ7BAEE.AOoBZgYBBAPwBAFrAvAEASUBZgYB+gAAABIFAwAUAK4AugEBrgBgBAFmAWAEAWYBwQEBZgEiAQDiAYMAAF4CgwAB8wKDAACgA0EBAKAD5QEBoANgBAFYBGAEAVgEAAABoAMAAAGgA6wAAV0DRgAArALj/wA3AuP/.AXYB4/8ArgDTAAABAH0CewQBBAAGA2YGAc0DZgYBhwLuBAHuAe4EAfsAAAASBQMAFACuALoBAa4AYAQBZgFgBAFmAcEBAWYBIgEA4gGDAABeAoMAAfMCgwAAoANBAQCgA+UBAaADYAQBWARgBAFYBAAAAaADAAAB.oAOsAAFdA0YAAKwC4/8ANwLj/wF2AeP/AK4A0wAAAQB9AnsEAQcAMQJmBgHFAmYGAboD7gQBLwPuBAF7AuMFAccB7gQBPAHuBAH8AAAAEgUEABQArgC6AQGuAGAEAWYBYAQBZgHBAQFmASIBAOIBgwAAXgKDAAHz.AoMAAKADQQEAoAPlAQGgA2AEAVgEYAQBWAQAAAGgAwAAAaADrAABXQNGAACsAuP/ADcC4/8BdgHj/wCuANMAAAEAfQJ7BAEEANkCEAYBpAMQBgGkA0YFAdkCRgUBBABSARAGAR0CEAYBHQJGBQFSAUYFAf0AAAC8.BAIAEACTApj/AUUC0P4AsQFW/gA1AVb+AaIAVv4BogDw/gEOAfD+AVoB8P4ArgE4/wDhAb7/AQICEgABPQBgBAEAAWAEAV4C9AABvANgBAF/BGAEAQQA6QJmBgGwA2YGAWoC7gQB0QHuBAH+AAAAFAUCABEAcwGo.AAFzAVb+AboAVv4BugAUBgFzARQGAXMBtgMBrQEaBABeAnsEANkCewQBpQN7BACkBDcDAKQELwIBpAQnAQClA+P/ANkC4/8BXgLj/wCtAUQAAAwA5QMvAgHlA/oCAD4D4QMArALhAwEaAuEDAHMB+gIAcwEvAgFz.AWQBABoCfQAArAJ9AAE+A30AAOUDZAEA/wAAALwEAwAQAJMCmP8BRQLQ/gCxAVb+ADUBVv4BogBW/gGiAPD+AQ4B8P4BWgHw/gCuATj/AOEBvv8BAgISAAE9AGAEAQABYAQBXgL0AAG8A2AEAX8EYAQBBAC8AhAG.AYcDEAYBhwNGBQG8AkYFAQQANQEQBgEAAhAGAQACRgUBNQFGBQEAAQAAeQUDAAQAkQExBwHnAzEHAecDnQYBkQGdBgEDALwCDgUBqgEnAgHPAycCAQgASgLVBQEvA9UFAWgFAAABlgQAAAEOBH8BAW0BfwEB5QAA.AAEQAAAAAQEBAADnBAMABAAfAfYFAXUD9gUBdQNiBQEfAWIFAQsAvgIzAgHfATMCADMBzQEAMwFSAQEzAfAAALQBfQAAIwJ9AAG8An0AAHUDVgEAdQMKAgF1AzMCARsALQR/AgEtBAAAAXUDAAABdQOqAAE2A0QA.AHoC4/8A8gHj/wFGAeP/AHsApAAAewBGAQF7AAMCAHgBwwIAcwLDAgF1A8MCAXUD1QIBdQNUAwDOAt8DADcC3wMB1wHfAwAhAbEDAM0AgwMBzQAtBAEyAVQEAPABewQASgJ7BAE9A3sEAC0EfwMAAgEAAHkFAwAO.AJUBkgcBCwKSBwEWAkcHAHcC/AYAzgL8BgEkA/wGAIQDRgcAkQOSBwEHBJIHAf0DAwcAXwNzBgDOAnMGAT0CcwYAnwEDBwADALwCDgUBqgEnAgHPAycCAQgASgLVBQEvA9UFAWgFAAABlgQAAAEOBH8BAW0BfwEB.5QAAAAEQAAAAAQMBAADnBAMADgAWAR8GAYwBHwYBlwHUBQD4AYkFAE8CiQUBpQKJBQAFA9MFABIDHwYBiAMfBgF+A5AFAOACAAUATwIABQG+AQAFACABkAUACwC+AjMCAd8BMwIAMwHNAQAzAVIBATMB8AAAtAF9.AAAjAn0AAbwCfQAAdQNWAQB1AwoCAXUDMwIBGwAtBH8CAS0EAAABdQMAAAF1A6oAATYDRAAAegLj/wDyAeP/AUYB4/8AewCkAAB7AEYBAXsAAwIAeAHDAgBzAsMCAXUDwwIBdQPVAgF1A1QDAM4C3wMANwLfAwHX.Ad8DACEBsQMAzQCDAwHNAC0EATIBVAQA8AF7BABKAnsEAT0DewQALQR/AwAEAQAAeQUDAAMAvAIOBQGqAScCAc8DJwIBCABKAtUFAS8D1QUBaAUAAAGWBAAAAQ4EfwEBbQF/AQHlAAAAARAAAAABFACcBAAAARMF.AAAB5gTD/wC7BGv/ALsETP8BuwQe/wDyBPD+ACgF8P4BSAXw/gCGBf/+AKUFDv8BpQWJ/gF/BX/+ADsFdf4AHQV1/gGjBHX+ADAEzP4AMAQp/wEwBFn/AGUEwv8ABQEAAOcEAwALAL4CMwIB3wEzAgAzAc0BADMB.UgEBMwHwAAC0AX0AACMCfQABvAJ9AAB1A1YBAHUDCgIBdQMzAgEbAC0EfwIBLQQAAAF1AwAAAXUDqgABNgNEAAB6AuP/APIB4/8BRgHj/wB7AKQAAHsARgEBewADAgB4AcMCAHMCwwIBdQPDAgF1A9UCAXUDVAMA.zgLfAwA3At8DAdcB3wMAIQGxAwDNAIMDAc0ALQQBMgFUBADwAXsEAEoCewQBPQN7BAAtBH8DABQAdwMAAAHuAwAAAcEDw/8AlgNr/wCWA0z/AZYDHv8AzQPw/gADBPD+ASME8P4AYQT//gCABA7/AYAEif4BWgR/./gAWBHX+APgDdf4BfgN1/gALA8z+AAsDKf8BCwNZ/wBAA8L/AAYBAACWBQIAGgAnBWIFAScFjQQBwQTsBADaA0oFAFgDSgUBWAJKBQBIAREEAEgB6QIBSAHCAQBYAokAAFgDiQAB2gOJAADBBOcAACcFRgEBJwVz.AAG9BCsAANAD4/8ATAPj/wH5AeP/AHMAggEAcwDpAgFzAFEEAPkB8AUATAPwBQHSA/AFAL8EqQUABABkA2sHAR0EawcBOQNjBgGgAmMGAQcBAABmBAIAGgDnAzUEAecDiQMBmQO0AwD8At8DAKwC3wMB+QHfAwAz.AfwCADMBLwIBMwFiAQD5AX8AAKwCfwAB/AJ/AACZA6oAAOcD1QAB5wMrAAGaAwcAAPUC4/8AmALj/wGbAeP/AHEAIQEAcQAvAgFxAEEDAJ4BewQApAJ7BAH5AnsEAJsDWAQABAAUA2YGAdsDZgYBlQLuBAH8Ae4E.AQgBAACWBQIABwDuAm0HAaoDbQcBfQRjBgHyA2MGAUwDFQcBpgJjBgEbAmMGARoAJwViBQEnBY0EAcEE7AQA2gNKBQBYA0oFAVgCSgUASAERBABIAekCAUgBwgEAWAKJAABYA4kAAdoDiQAAwQTnAAAnBUYBAScF.cwABvQQrAADQA+P/AEwD4/8B+QHj/wBzAIIBAHMA6QIBcwBRBAD5AfAFAEwD8AUB0gPwBQC/BKkFAAkBAABmBAIAGgDnAzUEAecDiQMBmQO0AwD8At8DAKwC3wMB+QHfAwAzAfwCADMBLwIBMwFiAQD5AX8AAKwC.fwAB/AJ/AACZA6oAAOcD1QAB5wMrAAGaAwcAAPUC4/8AmALj/wGbAeP/AHEAIQEAcQAvAgFxAEEDAJ4BewQApAJ7BAH5AnsEAJsDWAQABwBaAmYGAe4CZgYB4wPuBAFYA+4EAaQC4wUB8AHuBAFlAe4EAQoBAACW.BQIABADmAlAHAbIDUAcBsgODBgHmAoMGARoAJwViBQEnBY0EAcEE7AQA2gNKBQBYA0oFAVgCSgUASAERBABIAekCAUgBwgEAWAKJAABYA4kAAdoDiQAAwQTnAAAnBUYBAScFcwABvQQrAADQA+P/AEwD4/8B+QHj./wBzAIIBAHMA6QIBcwBRBAD5AfAFAEwD8AUB0gPwBQC/BKkFAAsBAABmBAMABABGAhQGAf4CFAYB/gIrBQFGAisFAQEApAJ7BAEaAOcDNQQB5wOJAwGZA7QDAPwC3wMArALfAwH5Ad8DADMB/AIAMwEvAgEzAWIB.APkBfwAArAJ/AAH8An8AAJkDqgAA5wPVAAHnAysAAZoDBwAA9QLj/wCYAuP/AZsB4/8AcQAhAQBxAC8CAXEAQQMAngF7BACkAnsEAfkCewQAmwNYBAAMAQAAlgUCABoAJwViBQEnBY0EAcEE7AQA2gNKBQBYA0oF.AVgCSgUASAERBABIAekCAUgBwgEAWAKJAABYA4kAAdoDiQAAwQTnAAAnBUYBAScFcwABvQQrAADQA+P/AEwD4/8B+QHj/wBzAIIBAHMA6QIBcwBRBAD5AfAFAEwD8AUB0gPwBQC/BKkFAAcAzwJjBgH8AW0HAYcC.bQcBLQO7BgHTA20HAV4EbQcBiwNjBgENAQAAZgQCABoA5wM1BAHnA4kDAZkDtAMA/ALfAwCsAt8DAfkB3wMAMwH8AgAzAS8CATMBYgEA+QF/AACsAn8AAfwCfwAAmQOqAADnA9UAAecDKwABmgMHAAD1AuP/AJgC.4/8BmwHj/wBxACEBAHEALwIBcQBBAwCeAXsEAKQCewQB+QJ7BACbA1gEAAcAPwLuBAFKAWYGAdUBZgYBiQJxBQE9A2YGAcgDZgYB0wLuBAEOAQAAKQYDAAcAjgJjBgG7AW0HAUYCbQcB7AK7BgGSA20HAR0EbQcB.SgNjBgEJAJMBLwUBkwGmAAGHAqYAAbwDpgAA2wS+AQDbBOwCAdsEGAQAvAMvBQCHAi8FAQkAyQDVBQFoAtUFARoE1QUAsAVsBACwBewCAbAFagEAGAQAAABoAgAAAckAAAABDwEAABQFAwARAKIDtgMBogMUBgFa.BBQGAVoEAAABogMAAAGiA6gAAWgDRAAAtwLj/wA7AuP/AXAB4/8AcQAnAQBxAC8CAXEANwMAcAF7BAA7AnsEAbcCewQAaAMaBAAMAC8BLwIBLwFkAQDWAX0AAGgCfQAB+gJ9AACiA2QBAKIDLwIBogP6AgD6AuED.AGgC4QMB1gHhAwAvAfoCAAQAFAUSBgHbBRIGAWYFmgQBzQSaBAEQAQAAMwYCAA0A0wDVBQFzAtUFASQE1QUAugVsBAC6BewCAboFagEAIwQAAABzAgAAAdMAAAAB0wC8AgEKALwCAQoATAMB0wBMAwENAJ4BLwUB.ngFMAwHuAkwDAe4CvAIBngG8AgGeAaYAAZECpgABxgOmAADlBL4BAOUE7AIB5QQYBADGAy8FAJECLwUBEQEAABQFAgAZAKIDtgMBogMEBQFcAgQFAVwCgQUBogOBBQGiAxQGAVoEFAYBWgSBBQH0BIEFAfQEBAUB.WgQEBQFaBAAAAaIDAAABogOoAAFoA0QAALcC4/8AOwLj/wFwAeP/AHEAJwEAcQAvAgFxADcDAHABewQAOwJ7BAG3AnsEAGgDGgQADAAvAS8CAS8BZAEA1gF9AABoAn0AAfoCfQAAogNkAQCiAy8CAaID+gIA+gLh.AwBoAuEDAdYB4QMALwH6AgASAQAADgUCAAwAyQDVBQF5BNUFAXkEKwUBkwErBQGTAXEDAVoEcQMBWgTHAgGTAccCAZMBqgABiwSqAAGLBAAAAckAAAABBAB2ATMHAcwDMwcBzAOfBgF2AZ8GARMBAADsBAMABABr.AfYFAcED9gUBwQNiBQFrAWIFARUAfwReAgF/BAQCATEBBAIBPQFGAQAKAn8AAMECfwABKwN/AADyA7MAAFQE5wABVAQ5AAHxAw8AACED4/8AtgLj/wGqAeP/AHEAGwEAcQAlAgFxADgDAJoBewQAlgJ7BAF4A3sE.AH8EWAMABwDHA5QCAcUDKwMAIAPfAwCYAt8DAf4B3wMARQExAwA3AZMCARQBAAAOBQIADgBoAW0HAd4BbQcB6wE3BwBOAv4GAKEC/gYB8wL+BgBUAzUHAGQDbQcB2gNtBwHQA/YGADADewYAoQJ7BgERAnsGAHIB.9QYADADJANUFAXkE1QUBeQQrBQGTASsFAZMBcQMBWgRxAwFaBMcCAZMBxwIBkwGqAAGLBKoAAYsEAAAByQAAAAEVAQAA7AQDAA4AXQFIBgHTAUgGAd4B/QUAPwKyBQCWArIFAewCsgUATAP8BQBZA0gGAc8DSAYB.xQO5BQAnAykFAJYCKQUBBQIpBQBnAbkFABUAfwReAgF/BAQCATEBBAIBPQFGAQAKAn8AAMECfwABKwN/AADyA7MAAFQE5wABVAQ5AAHxAw8AACED4/8AtgLj/wGqAeP/AHEAGwEAcQAlAgFxADgDAJoBewQAlgJ7.BAF4A3sEAH8EWAMABwDHA5QCAcUDKwMAIAPfAwCYAt8DAf4B3wMARQExAwA3AZMCARYBAAAOBQIABAA4AlAHAQQDUAcBBAODBgE4AoMGAQwAyQDVBQF5BNUFAXkEKwUBkwErBQGTAXEDAVoEcQMBWgTHAgGTAccC.AZMBqgABiwSqAAGLBAAAAckAAAABFwEAAOwEBAAEADgCFAYB8AIUBgHwAisFATgCKwUBAQCWAnsEARUAfwReAgF/BAQCATEBBAIBPQFGAQAKAn8AAMECfwABKwN/AADyA7MAAFQE5wABVAQ5AAHxAw8AACED4/8A.tgLj/wGqAeP/AHEAGwEAcQAlAgFxADgDAJoBewQAlgJ7BAF4A3sEAH8EWAMABwDHA5QCAcUDKwMAIAPfAwCYAt8DAf4B3wMARQExAwA3AZMCARgBAAAOBQIADADJANUFAXkE1QUBeQQrBQGTASsFAZMBcQMBWgRx.AwFaBMcCAZMBxwIBkwGqAAGLBKoAAYsEAAAByQAAAAEUAIQDAAAB+wMAAAHOA8P/AKMDa/8AowNM/wGjAx7/ANoD8P4AEATw/gEwBPD+AG4E//4AjQQO/wGNBIn+AWcEf/4AIwR1/gAFBHX+AYsDdf4AGAPM/gAY.Ayn/ARgDWf8ATQPC/wAZAQAA7AQDABUAfwReAgF/BAQCATEBBAIBPQFGAQAKAn8AAMECfwABKwN/AADyA7MAAFQE5wABVAQ5AAHxAw8AACED4/8AtgLj/wGqAeP/AHEAGwEAcQAlAgFxADgDAJoBewQAlgJ7BAF4.A3sEAH8EWAMABwDHA5QCAcUDKwMAIAPfAwCYAt8DAf4B3wMARQExAwA3AZMCARQAMAMAAAGnAwAAAXoDw/8ATwNr/wBPA0z/AU8DHv8AhgPw/gC8A/D+AdwD8P4AGgT//gA5BA7/ATkEif4BEwR//gDPA3X+ALED.df4BNwN1/gDEAsz+AMQCKf8BxAJZ/wD5AsL/ABoBAAAOBQIADADJANUFAXkE1QUBeQQrBQGTASsFAZMBcQMBWgRxAwFaBMcCAZMBxwIBkwGqAAGLBKoAAYsEAAAByQAAAAEHAEgCXQYBdQFnBwEAAmcHAaYCtQYB.TANnBwHXA2cHAQQDXQYBGwEAAOwEAwAVAH8EXgIBfwQEAgExAQQCAT0BRgEACgJ/AADBAn8AASsDfwAA8gOzAABUBOcAAVQEOQAB8QMPAAAhA+P/ALYC4/8BqgHj/wBxABsBAHEAJQIBcQA4AwCaAXsEAJYCewQB.eAN7BAB/BFgDAAcAxwOUAgHFAysDACAD3wMAmALfAwH+Ad8DAEUBMQMANwGTAgEHAEoC6QQBVQFhBgHgAWEGAZQCbAUBSANhBgHTA2EGAd4C6QQBHAEAADMGAgAHAP4CbQcBugNtBwGNBGMGAQIEYwYBXAMVBwG2.AmMGASsCYwYBHgDDBNUAAcMEZgIBeQNmAgF5AwwDAYsFDAMBiwWLAAEWBTgAAPwD4/8AXAPj/wH+AeP/AHMAfAEAcwDpAgFzAFcEAP4B8AUAXAPwBQHuA/AFAPUEqAUAZAViBQFkBYsEAfQE6gQA+ANKBQBtA0oF.AVsCSgUASAEYBABIAekCAUgBuwEAWwKJAABtA4kAAdgDiQAAgASuAAAdAQAAFAUDAAcAHgJmBgGyAmYGAacD7gQBHAPuBAFoAuMFAbQB7gQBKQHuBAEMAKIDPQIBogMFAwD9AuEDAGgC4QMB1AHhAwAvAQUDAC8B.PQIBLwF2AQDUAZoAAGgCmgAB/QKaAACiA3YBAB0AWgSLAAFaBG3/AFwDVv4AVgJW/gH1AVb+AEkBc/4A+ACR/gH4AET/AUkBGP8A5wHu/gA5Au7+Ae4C7v4AogOr/wCiA2oAAaIDxQABaQNiAAC3AgAAADsCAAAB.bQEAAABxADoBAHEAPQIBcQBBAwBtAXsEADsCewQBtwJ7BABpAxkEAKIDtgMBogNgBAFaBGAEAR4BAAAzBgIAHgDDBNUAAcMEZgIBeQNmAgF5AwwDAYsFDAMBiwWLAAEWBTgAAPwD4/8AXAPj/wH+AeP/AHMAfAEA.cwDpAgFzAFcEAP4B8AUAXAPwBQHuA/AFAPUEqAUAZAViBQFkBYsEAfQE6gQA+ANKBQBtA0oFAVsCSgUASAEYBABIAekCAUgBuwEAWwKJAABtA4kAAdgDiQAAgASuAAAOAOIBbQcBWAJtBwFlAjcHAMgC/gYAGwP+.BgFtA/4GAM4DNQcA3gNtBwFUBG0HAUoE9gYAqgN7BgAbA3sGAYsCewYA7AH1BgAfAQAAFAUDAAwAogM9AgGiAwUDAP0C4QMAaALhAwHUAeEDAC8BBQMALwE9AgEvAXYBANQBmgAAaAKaAAH9ApoAAKIDdgEAHQBa.BIsAAVoEbf8AXANW/gBWAlb+AfUBVv4ASQFz/gD4AJH+AfgARP8BSQEY/wDnAe7+ADkC7v4B7gLu/gCiA6v/AKIDagABogPFAAFpA2IAALcCAAAAOwIAAAFtAQAAAHEAOgEAcQA9AgFxAEEDAG0BewQAOwJ7BAG3.AnsEAGkDGQQAogO2AwGiA2AEAVoEYAQBDgBSAUgGAcgBSAYB0wH9BQA0ArIFAIsCsgUB4QKyBQBBA/wFAE4DSAYBxANIBgG6A7kFABwDKQUAiwIpBQH6ASkFAFwBuQUAIAEAADMGAgAEAPYCUAcBwgNQBwHCA4MG.AfYCgwYBHgDDBNUAAcMEZgIBeQNmAgF5AwwDAYsFDAMBiwWLAAEWBTgAAPwD4/8AXAPj/wH+AeP/AHMAfAEAcwDpAgFzAFcEAP4B8AUAXAPwBQHuA/AFAPUEqAUAZAViBQFkBYsEAfQE6gQA+ANKBQBtA0oFAVsC.SgUASAEYBABIAekCAUgBuwEAWwKJAABtA4kAAdgDiQAAgASuAAAhAQAAFAUEAAQADAIUBgHEAhQGAcQCKwUBDAIrBQEBAGoCewQBDACiAz0CAaIDBQMA/QLhAwBoAuEDAdQB4QMALwEFAwAvAT0CAS8BdgEA1AGa.AABoApoAAf0CmgAAogN2AQAdAFoEiwABWgRt/wBcA1b+AFYCVv4B9QFW/gBJAXP+APgAkf4B+ABE/wFJARj/AOcB7v4AOQLu/gHuAu7+AKIDq/8AogNqAAGiA8UAAWkDYgAAtwIAAAA7AgAAAW0BAAAAcQA6AQBx.AD0CAXEAQQMAbQF7BAA7AnsEAbcCewQAaQMZBACiA7YDAaIDYAQBWgRgBAEiAQAAMwYCAAQAGgNB/wHtA0H/AUkDAf4ByAIB/gEeAMME1QABwwRmAgF5A2YCAXkDDAMBiwUMAwGLBYsAARYFOAAA/APj/wBcA+P/.Af4B4/8AcwB8AQBzAOkCAXMAVwQA/gHwBQBcA/AFAe4D8AUA9QSoBQBkBWIFAWQFiwQB9ATqBAD4A0oFAG0DSgUBWwJKBQBIARgEAEgB6QIBSAG7AQBbAokAAG0DiQAB2AOJAACABK4AACMBAAAUBQMABADSAvUE.Af8B9QQBowI0BgEkAzQGAQwAogM9AgGiAwUDAP0C4QMAaALhAwHUAeEDAC8BBQMALwE9AgEvAXYBANQBmgAAaAKaAAH9ApoAAKIDdgEAHQBaBIsAAVoEbf8AXANW/gBWAlb+AfUBVv4ASQFz/gD4AJH+AfgARP8B.SQEY/wDnAe7+ADkC7v4B7gLu/gCiA6v/AKIDagABogPFAAFpA2IAALcCAAAAOwIAAAFtAQAAAHEAOgEAcQA9AgFxAEEDAG0BewQAOwJ7BAG3AnsEAGkDGQQAogO2AwGiA2AEAVoEYAQBJAEAAAQGAgAHAKQCbQcB.YANtBwEzBGMGAagDYwYBAgMVBwFcAmMGAdEBYwYBDADJANUFAZMB1QUBkwFxAwFxBHEDAXEE1QUBOwXVBQE7BQAAAXEEAAABcQTHAgGTAccCAZMBAAAByQAAAAElAQAAEgUCAAcAuABtBwF0AW0HAUcCYwYBvAFj.BgEWARUHAXAAYwYB5f9jBgEUAGQEpAIBZAQAAAGsAwAAAawDngIBrAM9AwAwA9sDALQC2wMBHwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAFAYBcwEUBgFzAbIDAbUBFwQAaAJ7BADdAnsEAZ4DewQAZASMAwAm.AQAAVAcCABQAcQHVBQE7AtUFATsC9QQBGQX1BAEZBdUFAeMF1QUB4wX1BAGLBvUEAYsGUQQB4wVRBAHjBQAAARkFAAABGQXHAgE7AscCATsCAAABcQEAAAFxAVEEAckAUQQByQD1BAFxAfUEAQQAOwJRBAE7AnED.ARkFcQMBGQVRBAEnAQAAjwUBABwAnwSkAgGfBAAAAecDAAAB5wOeAgHnAz0DAGsD2wMA7wLbAwFaAtsDAK4BHQMArgF5AgGuAQAAAfUAAAAB9QD2BAF4APYEAXgAmgUB9QCaBQH1ABQGAa4BFAYBrgGaBQEOA5oF.AQ4D9gQBrgH2BAGuAbIDAfABFwQAowJ7BAAYA3sEAdkDewQAnwSMAwAoAQAAXAICAB4AKgGuBgHxAM8GAdgA3QYAuQDoBgCtAOgGAYkA6AYAYQC2BgBhAIkGAWEAgwYB5P+DBgHk/+gGAEsAXgcAoQBeBwHFAF4H.AAIBTgcAMgEzBwFrARUHAYIBCAcApAH8BgCzAfwGAdMB/AYA+wEvBwD7AVgHAfsBXgcBeAJeBwF2AvoGAA8CgwYAuwGDBgGZAYMGAF4BkwYABADJANUFAZMB1QUBkwEAAAHJAAAAASkBAAA5AgMAHAAZAVoFAeAA.kQUBygClBQCpALgFAJwAuAUBdgC4BQBSAG8FAFAAHQUB0/8dBQHV/6QFADsANwYAlgA3BgG8ADcGAPwAGwYAIQH6BQFaAcMFAXABrwUAkQGcBQCeAZwFAcQBnAUA6AHlBQDqATcGAWcCNwYBZQKwBQD/AR0FAKQB.HQUBfgEdBQA+ATkFAAQAwQBgBAF5AWAEAXkBAAABwQAAAAEBAB0BewQBKgEAAFwCAgAEAAMAMQcBWQIxBwFZAp0GAQMAnQYBBADJANUFAZMB1QUBkwEAAAHJAAAAASsBAAA5AgMABADy//UFAUgC9QUBSAJhBQHy./2EFAQQAwQBgBAF5AWAEAXkBAAABwQAAAAEBAB0BewQBLAEAAFwCAgAOAPX/bQcBawBtBwF4ADcHANsA/gYALgH+BgGAAf4GAOEBNQcA8QFtBwFnAm0HAV0C9gYAvQF7BgAuAXsGAZ4AewYA///1BgAEAMkA1QUB.kwHVBQGTAQAAAckAAAABLQEAADkCAwAOAOT/SAYBWgBIBgFlAP0FAMYAsgUAHQGyBQFzAbIFANMB/AUA4AFIBgFWAkgGAUwCuQUArgEpBQAdASkFAYwAKQUA7v+5BQAEAMEAYAQBeQFgBAF5AQAAAcEAAAABAQAd.AXsEAS4BAABcAgIAFAAcAQAAAZMBAAABZgHD/wA7AWv/ADsBTP8BOwEe/wByAfD+AKgB8P4ByAHw/gAGAv/+ACUCDv8BJQKJ/gH/AX/+ALsBdf4AnQF1/gEjAXX+ALAAzP4AsAAp/wGwAFn/AOUAwv8ABADJANUF.AZMB1QUBkwEAAAHJAAAAAS8BAAA5AgMAFAACAQAAAXkBAAABTAHD/wAhAWv/ACEBTP8BIQEe/wBYAfD+AI4B8P4BrgHw/gDsAf/+AAsCDv8BCwKJ/gHlAX/+AKEBdf4AgwF1/gEJAXX+AJYAzP4AlgAp/wGWAFn/.AMsAwv8ABADBAGAEAXkBYAQBeQEAAAHBAAAAAQQAwQAUBgF5ARQGAXkBKwUBwQArBQEwAQAAXAICAAQAyQDVBQGTAdUFAZMBAAAByQAAAAEEAMkAUAcBlQFQBwGVAYMGAckAgwYBMQEAADkCAgAEAMEAYAQBeQFg.BAF5AQAAAcEAAAABAQAdAXsEATIBAAC4BAIADAAlA9UFAe8D1QUB7wNoAAHvA1r/ACIDZv4APwJm/gHyAWb+AfIBEP8BMQIQ/wG3AhD/ACUDpv8AJQNoAAEEAMkA1QUBkwHVBQGTAQAAAckAAAABMwEAAHIEBAAM.APkCYAQBsQNgBAGxA+z/AbEDFv8ADgNW/gBZAlb+ARMCVv4BEwLy/gFEAvL+Aa0C8v4A+QJT/wD5Auz/AQQA+QIUBgGxAxQGAbEDKwUB+QIrBQEEAMEAYAQBeQFgBAF5AQAAAcEAAAABBADBABQGAXkBFAYBeQEr.BQHBACsFATQBAABcAgIABwDQAG0HAYwBbQcBXwJjBgHUAWMGAS4BFQcBiABjBgH9/2MGAQwAyQDVBQGTAdUFAZMBaAABkwFa/wDGAGb+AOP/Zv4Blv9m/gGW/xD/AdX/EP8BWwAQ/wDJAKb/AMkAaAABNQEAADkC.AgAHANMAZgYBZwFmBgFcAu4EAdEB7gQBHQHjBQFpAO4EAd7/7gQBDADBAGAEAXkBYAQBeQHs/wF5ARb/ANYAVv4AIQBW/gHb/1b+Adv/8v4BDADy/gF1APL+AMEAU/8AwQDs/wE2AQAAPwUCAAQA1wJe/wGqA17/.AQYDHv4BhQIe/gELAMkA1QUBkwHVBQGTAV4DATEE1QUBNQXVBQFQAh0DAWoFAAABYAQAAAGTAc8CAZMBAAAByQAAAAE3AQAAogQCAAQAaAJe/wE7A17/AZcCHv4BFgIe/gELALoAFAYBcwEUBgFzAX0CAZgDYAQB.gwRgBAExAlQCAZwEAAABrAMAAAFzASMCAXMBAAABugAAAAE4AQAAogQBAAsAugBgBAFzAWAEAXMBewIBmANgBAGDBGAEATECUgIBnAQAAAGsAwAAAXMBIQIBcwEAAAG6AAAAATkBAAB1BAIABAClAWwHAV4CbAcB.egFkBgHhAGQGAQYAyQDVBQGTAdUFAZMBqgABagSqAAFqBAAAAckAAAABOgEAADkCAgAEAJEBbAcBSgJsBwFmAWQGAc0AZAYBBADBABQGAXkBFAYBeQEAAAHBAAAAATsBAAB1BAIABABXAl7/ASoDXv8BhgIe/gEF.Ah7+AQYAyQDVBQGTAdUFAZMBqgABagSqAAFqBAAAAckAAAABPAEAADkCAgAEANoAXv8BrQFe/wEJAR7+AYgAHv4BBADBABQGAXkBFAYBeQEAAAHBAAAAAT0BAAB1BAIABACfAtUFAWYD1QUB8QJdBAFYAl0EAQYA.yQDVBQGTAdUFAZMBqgABagSqAAFqBAAAAckAAAABPgEAAAADAgAEADkCFAYBAAMUBgGLApwEAfIBnAQBBADBABQGAXkBFAYBeQEAAAHBAAAAAT8BAAB1BAIABAAMA70DAd8DvQMB3wO/AgEMA78CAQYAyQDVBQGT.AdUFAZMBqgABagSqAAFqBAAAAckAAAABQAEAALwCAgAEALEBuQMBhAK5AwGEArsCAbEBuwIBBADBABQGAXkBFAYBeQEAAAHBAAAAAUEBAAB/BAEADgDTANUFAZ4B1QUBngFtAwHXAkgEAScD2QMBngHHAgGeAaoA.AXUEqgABdQQAAAHTAAAAAdMAOwIBPwDRAQHy/z8CAdMA3QIBQgEAAEYCAQAMAMcAFAYBfwEUBgF/AboDAfwBFAQBSAKqAwF/AR0DAX8BAAABxwAAAAHHAJoCAUwAQgIBAgCsAgHHADkDAUMBAAD8BQIABAD8AmwH.AbUDbAcB0QJkBgE4AmQGAQoAyQDVBQHZAdUFAW8E9AABbwTVBQEzBdUFATMFAAABIwQAAAGNAeEEAY0BAAAByQAAAAFEAQAAEgUCAAQAzQJtBgGUA20GAU4C9QQBtQH1BAEUAGQEpAIBZAQAAAGsAwAAAawDngIB.rAM9AwAwA9sDALQC2wMBHwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAYAQBcwFgBAFzAbIDAbUBFwQAaAJ7BADdAnsEAZ4DewQAZASMAwBFAQAA/AUCAAQAvAJe/wGPA17/AesCHv4BagIe/gEKAMkA1QUB2QHV.BQFvBPQAAW8E1QUBMwXVBQEzBQAAASMEAAABjQHhBAGNAQAAAckAAAABRgEAABIFAgAEAEwCXv8BHwNe/wF7Ah7+AfoBHv4BFABkBKQCAWQEAAABrAMAAAGsA54CAawDPQMAMAPbAwC0AtsDAR8C2wMAcwEdAwBz.AXkCAXMBAAABugAAAAG6AGAEAXMBYAQBcwGyAwG1ARcEAGgCewQA3QJ7BAGeA3sEAGQEjAMARwEAAPwFAgAKAMkA1QUB2QHVBQFvBPQAAW8E1QUBMwXVBQEzBQAAASMEAAABjQHhBAGNAQAAAckAAAABBwCXAlUG.AcQBXwcBTwJfBwH1Aq0GAZsDXwcBJgRfBwFTA1UGAUgBAAASBQIAFABkBKQCAWQEAAABrAMAAAGsA54CAawDPQMAMAPbAwC0AtsDAR8C2wMAcwEdAwBzAXkCAXMBAAABugAAAAG6AGAEAXMBYAQBcwGyAwG1ARcE.AGgCewQA3QJ7BAGeA3sEAGQEjAMABwBDAu4EAU4BZgYB2QFmBgGNAnEFAUEDZgYBzANmBgHXAu4EAUkBAACCBgIAFAC5BaQCAbkFAAABAQUAAAEBBZ4CAQEFPQMAhQTbAwAJBNsDAXQD2wMAyAIdAwDIAnkCAcgC.AAABDwIAAAEPAmAEAcgCYAQByAKyAwEKAxcEAL0DewQAMgR7BAHzBHsEALkFjAMABgAfAdUFAfIB1QUB8gE9BQFOAf4DAc0A/gMBHwE9BQFKAQAA/AUBAB0AUAR/AwFQBCsFAB0DKwUBagIrBQCTASwEAJMBTgMB.kwEAAAHJAAAAAckA1QUBkwHVBQGTAeQEAeEBagUASgKtBQG0AvAFAE0D8AUBMATwBQAZBbEEABkFfQMBGQXs/wEZBRf/AMgEtv4BdgRW/gDBA1b+AWoDVv4BagPy/gGbA/L+AQEE8v4AUARM/wBQBOz/AUsBAAAS.BQEAIABkBKQCAWQE7P8BZAQW/wASBLb+AcEDVv4ADANW/gEOAlb+AQ4C8v4B9wLy/gFgA/L+AIYDIv8BrANT/wCsA+z/AawDngIBrAM9AwAwA9sDALQC2wMBHwLbAwBzAR0DAHMBeQIBcwEAAAG6AAAAAboAYAQB.cwFgBAFzAbIDAbUBFwQADgJJBAFoAnsEAN0CewQBngN7BAABBAQEAWQEjAMATAEAAEwGAwAEAPwBMQcBUgQxBwFSBJ0GAfwBnQYBDAAnA0wFAUsCTAUASAEEBABIAekCAUgBzwEASwKHAAAnA4cAAQMEhwAABAXP.AQAEBekCAQQFBAQAAwRMBQAMACcD8AUBYQTwBQDZBUsEANkF6QIB2QWIAQBhBOP/ACcD4/8B7AHj/wBzAIcBAHMA6QIBcwBLBADsAfAFAE0BAADlBAMABABIAfUFAZ4D9QUBngNhBQFIAWEFAQwAcwLfAwHfAd8D.ADMB+AIAMwEvAgEzAWYBAN4BfwAAcwJ/AAEGA38AALIDZwEAsgMvAgGyA/YCAAYD3wMADABzAnsEAWMDewQAdQRDAwB1BC8CAXUEHAEAYwPj/wBzAuP/AYIB4/8AcQAcAQBxAC8CAXEAQwMAggF7BABOAQAATAYD.AA4A7gFtBwFkAm0HAXECNwcA1AL+BgAnA/4GAXkD/gYA2gM1BwDqA20HAWAEbQcBVgT2BgC2A3sGACcDewYBlwJ7BgD4AfUGAAwAJwNMBQFLAkwFAEgBBAQASAHpAgFIAc8BAEsChwAAJwOHAAEDBIcAAAQFzwEA.BAXpAgEEBQQEAAMETAUADAAnA/AFAWEE8AUA2QVLBADZBekCAdkFiAEAYQTj/wAnA+P/AewB4/8AcwCHAQBzAOkCAXMASwQA7AHwBQBPAQAA5QQDAA4AOgFIBgGwAUgGAbsB/QUAHAKyBQBzArIFAckCsgUAKQP8.BQA2A0gGAawDSAYBogO5BQAEAykFAHMCKQUB4gEpBQBEAbkFAAwAcwLfAwHfAd8DADMB+AIAMwEvAgEzAWYBAN4BfwAAcwJ/AAEGA38AALIDZwEAsgMvAgGyA/YCAAYD3wMADABzAnsEAWMDewQAdQRDAwB1BC8C.AXUEHAEAYwPj/wBzAuP/AYIB4/8AcQAcAQBxAC8CAXEAQwMAggF7BABQAQAATAYEAAQAIARrBwHZBGsHAfUDYwYBXANjBgEEANECawcBigNrBwGmAmMGAQ0CYwYBDAAnA0wFAUsCTAUASAEEBABIAekCAUgBzwEA.SwKHAAAnA4cAAQMEhwAABAXPAQAEBekCAQQFBAQAAwRMBQAMACcD8AUBYQTwBQDZBUsEANkF6QIB2QWIAQBhBOP/ACcD4/8B7AHj/wBzAIcBAHMA6QIBcwBLBADsAfAFAFEBAADlBAQABACcA2YGAU4EZgYBVgPu.BAHPAu4EAQQATgJmBgH4AmYGARkC7gQBkAHuBAEMAHMC3wMB3wHfAwAzAfgCADMBLwIBMwFmAQDeAX8AAHMCfwABBgN/AACyA2cBALIDLwIBsgP2AgAGA98DAAwAcwJ7BAFjA3sEAHUEQwMAdQQvAgF1BBwBAGMD.4/8AcwLj/wGCAeP/AHEAHAEAcQAvAgFxAEMDAIIBewQAUgEAAI8IAgARAPoH1QUB+gcrBQEUBSsFARQFcQMB2wdxAwHbB8cCARQFxwIBFAWqAAEMCKoAAQwIAAAB4wMAAAEyAgAAAHMAfAEAcwDsAgFzAFkEADIC.1QUA4wPVBQEJAEoEKwUByQMrBQGIAisFAEgBDAQASAHsAgFIAcsBAIgCqgAAyQOqAAFKBKoAAVMBAAAvCAMABwAKB5QCAQgHLAMAZAbfAwDbBd8DAUIF3wMAiQQxAwB7BJMCASEAwwdeAgHDBwQCAXUEBAIBgQRG.AQBNBX8AAAQGfwABbgZ/AAA2B7MAAJgH5wABmAc5AAE0Bw8AAGQG4/8A+gXj/wFaBeP/AGgEUQAAFwS+AAHQA1AAAP8C4/8AcwLj/wGCAeP/AHEAHAEAcQAvAgFxAEMDAIIBewQAcwJ7BAH/AnsEANIDDAQAFASg.AwFiBAsEAEoFewQA2QV7BAG7BnsEAMMHWAMADABzAt8DAd8B3wMAMwH4AgAzAS8CATMBZgEA3gF/AABzAn8AAQYDfwAAsgNnAQCyAy8CAbID9gIABgPfAwBUAQAAjwUDAAQAzAJsBwGFA2wHAaECZAYBCAJkBgEU.AI0DvAIBzgOmAgBJBBYCAIcEmAEBVAUAAAF7BAAAAbwDfwEBcgMVAgDnAncCAG8CdwIBkwF3AgGTAQAAAckAAAAByQDVBQGRAtUFAZED1QUAjQT/BACNBCcEAY0EmgMACgTgAgAJAJMBLwUBkwEdAwGRAh0DASMD.HQMAuAOkAwC4AycEAbgDqgQAIwMvBQCRAi8FAVUBAABKAwIABADNAm0GAZQDbQYBTgL1BAG1AfUEARIASgO0AwErA8YDAOIC1wMAtgLXAwEaAtcDAHMBDAMAcwFOAgFzAQAAAboAAAABugBgBAFzAWAEAXMBsgMB.rQEYBABnAnsEAOwCewQB/wJ7BAAtA3YEAEkDcQQBVgEAAI8FAwAEAMwCXv8BnwNe/wH7Ah7+AXoCHv4BFACNA7wCAc4DpgIASQQWAgCHBJgBAVQFAAABewQAAAG8A38BAXIDFQIA5wJ3AgBvAncCAZMBdwIBkwEA.AAHJAAAAAckA1QUBkQLVBQGRA9UFAI0E/wQAjQQnBAGNBJoDAAoE4AIACQCTAS8FAZMBHQMBkQIdAwEjAx0DALgDpAMAuAMnBAG4A6oEACMDLwUAkQIvBQFXAQAASgMCAAQA1ABe/wGnAV7/AQMBHv4BggAe/gES.AEoDtAMBKwPGAwDiAtcDALYC1wMBGgLXAwBzAQwDAHMBTgIBcwEAAAG6AAAAAboAYAQBcwFgBAFzAbIDAa0BGAQAZwJ7BADsAnsEAf8CewQALQN2BABJA3EEAVgBAACPBQMAFACNA7wCAc4DpgIASQQWAgCHBJgB.AVQFAAABewQAAAG8A38BAXIDFQIA5wJ3AgBvAncCAZMBdwIBkwEAAAHJAAAAAckA1QUBkQLVBQGRA9UFAI0E/wQAjQQnBAGNBJoDAAoE4AIACQCTAS8FAZMBHQMBkQIdAwEjAx0DALgDpAMAuAMnBAG4A6oEACMD.LwUAkQIvBQEHAB8CVQYBTAFfBwHXAV8HAX0CrQYBIwNfBwGuA18HAdsCVQYBWQEAAEoDAgASAEoDtAMBKwPGAwDiAtcDALYC1wMBGgLXAwBzAQwDAHMBTgIBcwEAAAG6AAAAAboAYAQBcwFgBAFzAbIDAa0BGAQA.ZwJ7BADsAnsEAf8CewQALQN2BABJA3EEAQcA0QHuBAHcAGYGAWcBZgYBGwJxBQHPAmYGAVoDZgYBZQLuBAFaAQAAFAUCAAQAzAJsBwGFA2wHAaECZAYBCAJkBgEoAEgEpAUBSATfBAHVAxYFAAkDTAUAqgJMBQEF.AkwFAFIBzAQAUgFWBAFSAfMDAMkBjgMAbwJvAwHpAlYDAcsDKwMAogRSAgCiBJwBAaIEwwAAfwPj/wBmAuP/AfwB4/8ADQETAACNAEIAAY0AEgEBCAHNAAD0AYcAAGYChwABEwOHAADPAw8BAM8DjQEBzwP7AQBI.A3cCAK4ClgIBMwKuAgFRAdsCAIcAmwMAhwBGBAGHAAwFAJ4B8AUAkwLwBQH8AvAFANYDygUAWwEAACsEAgAEAM0CbQYBlANtBgFOAvUEAbUB9QQBKACLAz8EAYsDkQMBPQO5AwCVAuEDADsC4QMBsgHhAwApAY0D.ACkBOQMBKQH5AgCLAbACAB8CjwIBXgKBAgEiA1cCAMcDvgEAxwM1AQHHA5kAANAC4/8A+AHj/wGeAeP/ANsABgAAbwApAAFvAOcAAdUAsgAAmwF9AAD8AX0AAX4CfQAACgPWAAAKAycBAQoDcgEApQLCAQD6AecB.AboB9gEBDwEaAgB3AK8CAHcAMQMBdwDPAwBXAXsEACUCewQBiwJ7BAA/A10EAFwBAAAUBQIABwA1Am0HAfECbQcBxANjBgE5A2MGAZMCFQcB7QFjBgFiAWMGASgASASkBQFIBN8EAdUDFgUACQNMBQCqAkwFAQUC.TAUAUgHMBABSAVYEAVIB8wMAyQGOAwBvAm8DAekCVgMBywMrAwCiBFICAKIEnAEBogTDAAB/A+P/AGYC4/8B/AHj/wANARMAAI0AQgABjQASAQEIAc0AAPQBhwAAZgKHAAETA4cAAM8DDwEAzwONAQHPA/sBAEgD.dwIArgKWAgEzAq4CAVEB2wIAhwCbAwCHAEYEAYcADAUAngHwBQCTAvAFAfwC8AUA1gPKBQBdAQAAKwQCAAcA2wFmBgFvAmYGAWQD7gQB2QLuBAElAuMFAXEB7gQB5gDuBAEoAIsDPwQBiwORAwE9A7kDAJUC4QMA.OwLhAwGyAeEDACkBjQMAKQE5AwEpAfkCAIsBsAIAHwKPAgFeAoECASIDVwIAxwO+AQDHAzUBAccDmQAA0ALj/wD4AeP/AZ4B4/8A2wAGAABvACkAAW8A5wAB1QCyAACbAX0AAPwBfQABfgJ9AAAKA9YAAAoDJwEB.CgNyAQClAsIBAPoB5wEBugH2AQEPARoCAHcArwIAdwAxAwF3AM8DAFcBewQAJQJ7BAGLAnsEAD8DXQQAXgEAABQFAgAoAEgEpAUBSATfBAHVAxYFAAkDTAUAqgJMBQEFAkwFAFIBzAQAUgFWBAFSAfMDAMkBjgMA.bwJvAwHpAlYDAcsDKwMAogRSAgCiBJwBAaIEwwAAfwPj/wBmAuP/AfwB4/8ADQETAACNAEIAAY0AEgEBCAHNAAD0AYcAAGYChwABEwOHAADPAw8BAM8DjQEBzwP7AQBIA3cCAK4ClgIBMwKuAgFRAdsCAIcAmwMA.hwBGBAGHAAwFAJ4B8AUAkwLwBQH8AvAFANYDygUAFADfAgAAARYDwv8ATANZ/wBMAyn/AUwD0P4A1AJ1/gBeAnX+ATACdf4A2QGB/gCuAY3+Aa4BEP8B0AH//gAaAvD+AEkC8P4BhALw/gDAAiD/AMACTv8BwAJs./wCVAsP/AGgCAAABXwEAACsEAgAoAIsDPwQBiwORAwE9A7kDAJUC4QMAOwLhAwGyAeEDACkBjQMAKQE5AwEpAfkCAIsBsAIAHwKPAgFeAoECASIDVwIAxwO+AQDHAzUBAccDmQAA0ALj/wD4AeP/AZ4B4/8A2wAG.AABvACkAAW8A5wAB1QCyAACbAX0AAPwBfQABfgJ9AAAKA9YAAAoDJwEBCgNyAQClAsIBAPoB5wEBugH2AQEPARoCAHcArwIAdwAxAwF3AM8DAFcBewQAJQJ7BAGLAnsEAD8DXQQAFABrAgAAAaICwv8A2AJZ/wDY.Ain/AdgC0P4AYAJ1/gDqAXX+AbwBdf4AZQGB/gA6AY3+AToBEP8BXAH//gCmAfD+ANUB8P4BEALw/gBMAiD/AEwCTv8BTAJs/wAhAsP/APQBAAABYAEAABQFAgAoAEgEpAUBSATfBAHVAxYFAAkDTAUAqgJMBQEF.AkwFAFIBzAQAUgFWBAFSAfMDAMkBjgMAbwJvAwHpAlYDAcsDKwMAogRSAgCiBJwBAaIEwwAAfwPj/wBmAuP/AfwB4/8ADQETAACNAEIAAY0AEgEBCAHNAAD0AYcAAGYChwABEwOHAADPAw8BAM8DjQEBzwP7AQBI.A3cCAK4ClgIBMwKuAgFRAdsCAIcAmwMAhwBGBAGHAAwFAJ4B8AUAkwLwBQH8AvAFANYDygUABwAtAmMGAVoBbQcB5QFtBwGLArsGATEDbQcBvANtBwHpAmMGAWEBAAArBAMAKACLAz8EAYsDkQMBPQO5AwCVAuED.ADsC4QMBsgHhAwApAY0DACkBOQMBKQH5AgCLAbACAB8CjwIBXgKBAgEiA1cCAMcDvgEAxwM1AQHHA5kAANAC4/8A+AHj/wGeAeP/ANsABgAAbwApAAFvAOcAAdUAsgAAmwF9AAD8AX0AAX4CfQAACgPWAAAKAycB.AQoDcgEApQLCAQD6AecBAboB9gEBDwEaAgB3AK8CAHcAMQMBdwDPAwBXAXsEACUCewQBiwJ7BAA/A10EAAcA4QHuBAHsAGYGAXcBZgYBKwJxBQHfAmYGAWoDZgYBdQLuBAEBACcCewQBYgEAAOMEAgAUAKQCAAAB.2wLC/wARA1n/ABEDKf8BEQPQ/gCZAnX+ACMCdf4B9QF1/gCeAYH+AHMBjf4BcwEQ/wGVAf/+AN8B8P4ADgLw/gFJAvD+AIUCIP8AhQJO/wGFAmz/AFoCw/8ALQIAAAEIAPr/1QUB6QTVBQHpBCsFAdcCKwUB1wIA.AAEMAgAAAQwCKwUB+v8rBQFjAQAAIwMCABQANQIAAAFsAsL/AKICWf8AogIp/wGiAtD+ACoCdf4AtAF1/gGGAXX+AC8Bgf4ABAGN/gEEARD/ASYB//4AcAHw/gCfAfD+AdoB8P4AFgIg/wAWAk7/ARYCbP8A6wHD./wC+AQAAARQAdwGeBQF3AWAEAfICYAQB8gLRAwF3AdEDAXcBcQEBdwHoAADCAZoAADUCmgAB8gKaAAHyAgAAATUCAAABYAEAAAC+AJ8AAL4AcQEBvgDRAwE3ANEDATcAYAQBvgBgBAG+AJ4FAWQBAADjBAIACAD6./9UFAekE1QUB6QQrBQHXAisFAdcCAAABDAIAAAEMAisFAfr/KwUBBwAVAlUGAUIBXwcBzQFfBwFzAq0GARkDXwcBpANfBwHRAlUGAWUBAAAjAwIAFAB3AZ4FAXcBYAQB8gJgBAHyAtEDAXcB0QMBdwFxAQF3AegA.AMIBmgAANQKaAAHyApoAAfICAAABNQIAAAFgAQAAAL4AnwAAvgBxAQG+ANEDATcA0QMBNwBgBAG+AGAEAb4AngUBBAA3AoIGAf4CggYBiQIKBQHwAQoFAWYBAADjBAEAEAD6/9UFAekE1QUB6QQrBQHXAisFAdcC.6wIB4APrAgHgA0ECAdcCQQIB1wIAAAEMAgAAAQwCQQIBAwFBAgEDAesCAQwC6wIBDAIrBQH6/ysFAWcBAAAjAwEAHgB3AZ4FAXcBYAQB8gJgBAHyAtEDAXcB0QMBdwHoAgHyAugCAfICWgIBdwFaAgF3AXEBAXcB.6AAAnAHBAAHCAZoAADUCmgAB8gKaAAHyAgAAATUCAAABYAEAAAAPAVAAAb4AnwAAvgBxAQG+AFoCATcAWgIBNwDoAgG+AOgCAb4A0QMBNwDRAwE3AGAEAb4AYAQBvgCeBQFoAQAA2wUCAB4A6gKuBgGxAs8GAZgC.3QYAeQLoBgBtAugGAUkC6AYAIQK2BgAhAokGASECgwYBpAGDBgGkAegGAAsCXgcAYQJeBwGFAl4HAMICTgcA8gIzBwErAxUHAUIDCAcAZAP8BgBzA/wGAZMD/AYAuwMvBwC7A1gHAbsDXgcBOAReBwE2BPoGAM8D.gwYAewODBgFZA4MGAB4DkwYAEgCyANUFAX0B1QUBfQFKAgF9AVoBACsChwAA7gKHAAGwA4cAAF4EWgEAXgRKAgFeBNUFASkF1QUBKQUxAgEpBQ0BAAgE4/8A7gLj/wHTAeP/ALIADQEAsgAxAgFpAQAAEgUDABwA.fwJaBQFGApEFATACpQUADwK4BQACArgFAdwBuAUAuAFvBQC2AR0FATkBHQUBOwGkBQChATcGAPwBNwYBIgI3BgBiAhsGAIcC+gUBwALDBQHWAq8FAPcCnAUABAOcBQEqA5wFAE4D5QUAUAM3BgHNAzcGAcsDsAUA.ZQMdBQAKAx0FAeQCHQUApAI5BQAUAK4AugEBrgBgBAFmAWAEAWYBwQEBZgEiAQDiAYMAAF4CgwAB8wKDAACgA0EBAKAD5QEBoANgBAFYBGAEAVgEAAABoAMAAAGgA6wAAV0DRgAArALj/wA3AuP/AXYB4/8ArgDT.AAABAH0CewQBagEAANsFAgAEAMMBMQcBGQQxBwEZBJ0GAcMBnQYBEgCyANUFAX0B1QUBfQFKAgF9AVoBACsChwAA7gKHAAGwA4cAAF4EWgEAXgRKAgFeBNUFASkF1QUBKQUxAgEpBQ0BAAgE4/8A7gLj/wHTAeP/.ALIADQEAsgAxAgFrAQAAEgUDAAQAWAH1BQGuA/UFAa4DYQUBWAFhBQEUAK4AugEBrgBgBAFmAWAEAWYBwQEBZgEiAQDiAYMAAF4CgwAB8wKDAACgA0EBAKAD5QEBoANgBAFYBGAEAVgEAAABoAMAAAGgA6wAAV0D.RgAArALj/wA3AuP/AXYB4/8ArgDTAAABAH0CewQBbAEAANsFAgAOALUBbQcBKwJtBwE4AjcHAJsC/gYA7gL+BgFAA/4GAKEDNQcAsQNtBwEnBG0HAR0E9gYAfQN7BgDuAnsGAV4CewYAvwH1BgASALIA1QUBfQHV.BQF9AUoCAX0BWgEAKwKHAADuAocAAbADhwAAXgRaAQBeBEoCAV4E1QUBKQXVBQEpBTECASkFDQEACATj/wDuAuP/AdMB4/8AsgANAQCyADECAW0BAAASBQMADgBKAUgGAcABSAYBywH9BQAsArIFAIMCsgUB2QKy.BQA5A/wFAEYDSAYBvANIBgGyA7kFABQDKQUAgwIpBQHyASkFAFQBuQUAFACuALoBAa4AYAQBZgFgBAFmAcEBAWYBIgEA4gGDAABeAoMAAfMCgwAAoANBAQCgA+UBAaADYAQBWARgBAFYBAAAAaADAAABoAOsAAFd.A0YAAKwC4/8ANwLj/wF2AeP/AK4A0wAAAQB9AnsEAW4BAADbBQMAEgCyANUFAX0B1QUBfQFKAgF9AVoBACsChwAA7gKHAAGwA4cAAF4EWgEAXgRKAgFeBNUFASkF1QUBKQUxAgEpBQ0BAAgE4/8A7gLj/wHTAeP/.ALIADQEAsgAxAgEMAIgDXQYBiAOcBgAwA/QGAPAC9AYBrwL0BgBYAp0GAFgCXQYBWAIcBgCvAsUFAPACxQUBMAPFBQCIAx0GAAwAAgRdBgECBOoFAGMDSgUA8AJKBQF9AkoFAN4B6gUA3gFdBgHeAdAGAH0CbwcA.8AJvBwFjA28HAAIE0AYAbwEAABIFBAAUAK4AugEBrgBgBAFmAWAEAWYBwQEBZgEiAQDiAYMAAF4CgwAB8wKDAACgA0EBAKAD5QEBoANgBAFYBGAEAVgEAAABoAMAAAGgA6wAAV0DRgAArALj/wA3AuP/AXYB4/8A.rgDTAAABAH0CewQBDAAUA7gFARQD9wUAvAJPBgB8Ak8GATsCTwYA5AH4BQDkAbgFAeQBdwUAOwIgBQB8AiAFAbwCIAUAFAN4BQAMAI4DuAUBjgNFBQDvAqUEAHwCpQQBCQKlBABqAUUFAGoBuAUBagErBgAJAsoG.AHwCygYB7wLKBgCOAysGAHABAADbBQMABADnA2sHAaAEawcBvANjBgEjA2MGAQQAmAJrBwFRA2sHAW0CYwYB1AFjBgESALIA1QUBfQHVBQF9AUoCAX0BWgEAKwKHAADuAocAAbADhwAAXgRaAQBeBEoCAV4E1QUB.KQXVBQEpBTECASkFDQEACATj/wDuAuP/AdMB4/8AsgANAQCyADECAXEBAAASBQQABACsA2YGAV4EZgYBZgPuBAHfAu4EAQQAXgJmBgEIA2YGASkC7gQBoAHuBAEUAK4AugEBrgBgBAFmAWAEAWYBwQEBZgEiAQDi.AYMAAF4CgwAB8wKDAACgA0EBAKAD5QEBoANgBAFYBGAEAVgEAAABoAMAAAGgA6wAAV0DRgAArALj/wA3AuP/AXYB4/8ArgDTAAABAH0CewQBcgEAANsFAgASALIA1QUBfQHVBQF9AUoCAX0BWgEAKwKHAADuAocA.AbADhwAAXgRaAQBeBEoCAV4E1QUBKQXVBQEpBTECASkFDQEACATj/wDuAuP/AdMB4/8AsgANAQCyADECARQAsgIAAAEpAwAAAfwCw/8A0QJr/wDRAkz/AdECHv8ACAPw/gA+A/D+AV4D8P4AnAP//gC7Aw7/AbsD.if4BlQN//gBRA3X+ADMDdf4BuQJ1/gBGAsz+AEYCKf8BRgJZ/wB7AsL/AHMBAAASBQMAFACuALoBAa4AYAQBZgFgBAFmAcEBAWYBIgEA4gGDAABeAoMAAfMCgwAAoANBAQCgA+UBAaADYAQBWARgBAFYBAAAAaAD.AAABoAOsAAFdA0YAAKwC4/8ANwLj/wF2AeP/AK4A0wAAAQB9AnsEARQA3wMAAAFWBAAAASkEw/8A/gNr/wD+A0z/Af4DHv8ANQTw/gBrBPD+AYsE8P4AyQT//gDoBA7/AegEif4BwgR//gB+BHX+AGAEdf4B5gN1./gBzA8z+AHMDKf8BcwNZ/wCoA8L/AHQBAADpBwIABwCXA3QHAVMEdAcBJgVqBgGbBGoGAfUDHAcBTwNqBgHEAmoGAQ0ARADVBQEQAdUFAUoC5wABgwPVBQFmBNUFAaAF5wAB2QbVBQGmB9UFAS8GAAABMQUAAAH2.AxAFAbgCAAABugEAAAF1AQAAiwYCAAcA+wJtBgGPA20GAYQE9QQB+QP1BAFFA+oFAZEC9QQBBgL1BAENAFYAYAQBDgFgBAH0AfYAAdkCYAQBsgNgBAGYBPYAAX0FYAQBNQZgBAEQBQAAATcEAAABRgOWAwFUAgAA.AXsBAAABdgEAAOMEAgAHABQCdAcB0AJ0BwGjA2oGARgDagYBcgIcBwHMAWoGAUEBagYBCQD8/9UFAdUA1QUBcwJvAwEOBNUFAecE1QUB1wLHAgHXAgAAAQwCAAABDALHAgF3AQAAvAQCAAcAFAJtBgGoAm0GAZ0D.9QQBEgP1BAFeAuoFAaoB9QQBHwH1BAEQAJMCmP8BRQLQ/gCxAVb+ADUBVv4BogBW/gGiAPD+AQ4B8P4BWgHw/gCuATj/AOEBvv8BAgISAAE9AGAEAQABYAQBXgL0AAG8A2AEAX8EYAQBeAEAAOMEAwAJAPz/1QUB.1QDVBQFzAm8DAQ4E1QUB5wTVBQHXAscCAdcCAAABDAIAAAEMAscCAQQA0QJOBwGcA04HAZwDgwYB0QKDBgEEAEoBTgcBFQJOBwEVAoMGAUoBgwYBeQEAAHsFAgAEAMwCbAcBhQNsBwGhAmQGAQgCZAYBCgBzANUF.AQgF1QUBCAU7BQFYAaoAAR8FqgABHwUAAAFcAAAAAVwAmgABDAQrBQFzACsFAXoBAAAzBAIABADNAm0GAZQDbQYBTgL1BAG1AfUEAQoAcQBgBAHbA2AEAdsDuAMBJwGTAAHbA5MAAdsDAAABWAAAAAFYAKgAAQwD.zQMBcQDNAwF7AQAAewUCAAQAWAJQBwEkA1AHASQDgwYBWAKDBgEKAHMA1QUBCAXVBQEIBTsFAVgBqgABHwWqAAEfBQAAAVwAAAABXACaAAEMBCsFAXMAKwUBfAEAADMEAwAEALkBFAYBcQIUBgFxAisFAbkBKwUB.AQAXAnsEAQoAcQBgBAHbA2AEAdsDuAMBJwGTAAHbA5MAAdsDAAABWAAAAAFYAKgAAQwDzQMBcQDNAwF9AQAAewUCAAoAcwDVBQEIBdUFAQgFOwUBWAGqAAEfBaoAAR8FAAABXAAAAAFcAJoAAQwEKwUBcwArBQEH.AGACYwYBjQFtBwEYAm0HAb4CuwYBZANtBwHvA20HARwDYwYBfgEAADMEAgAKAHEAYAQB2wNgBAHbA7gDAScBkwAB2wOTAAHbAwAAAVgAAAABWACoAAEMA80DAXEAzQMBBwDRAe4EAdwAZgYBZwFmBgEbAnEFAc8C.ZgYBWgNmBgFlAu4EAX8BAADRAgEAEQCYAQAAAd8AAAAB3wDRAwEvANEDAS8AYAQB3wBgBAHfAK4EAd8AaQUAjQEUBgBKAhQGAfgCFAYB+AJ7BQFIAnsFAeUBewUAvgFTBQGYASoFAJgBwwQBEyAAAAAEAQAEAGQA.eQIBnAN5AgGcA+kBAWQA6QEBFCAAAAAIAQAEAGQAeQIBnAd5AgGcB+kBAWQA6QEBGCAAAIsCAQAGAIEB6QMBrgDpAwGuAJYEAVIB1QUB0wHVBQGBAZYEARkgAACLAgEABgAEAdUFAdcB1QUB1wE9BQEzAf4DAbIA./gMBBAE9BQEaIAAAiwIBAAYAAAH+AAHTAf4AAdMBUgABLwES/wGuABL/AQABUgABHCAAACUEAgAGAIEB6QMBrgDpAwGuAJYEAVIB1QUB0wHVBQGBAZYEAQYAGwPpAwFIAukDAUgClgQB7ALVBQFtA9UFARsDlgQB.HSAAACUEAgAGAAAB1QUB0wHVBQHTASkFAS8B6QMBrgDpAwEAASkFAQYAmgLVBQFtA9UFAW0DKQUByQLpAwFIAukDAZoCKQUBHiAAACUEAgAGAJoC/gABbQP+AAFtA1IAAckCEv8BSAIS/wGaAlIAAQYAAAH+AAHT.Af4AAdMBUgABLwES/wGuABL/AQABUgABIiAAALgEAQAMADMB+gIBMwF2AwDgASEEAF4CIQQB2gIhBACFA3YDAIUD+gIBhQN9AgDZAtEBAFwC0QEB3wHRAQAzAX0CACYgAAAACAMABACWA/4AAWoE/gABagQAAAGW.AwAAAQQAPwb+AAEUB/4AARQHAAABPwYAAAEEAOwA/gABwQH+AAHBAQAAAewAAAABrCAAABcFAQAyAI8EYgUBjwSNBAE0BPYEAIsDUAUAJQNQBQGIAlAFAL4BiAQAngHNAwHfA80DAagDUgMBjgFSAwGMAToDAIsB.DAMAiwHpAgGLAckCAIwBmwIAjgGDAgFMA4MCARQDCAIBngEIAgG+AU0BAIgCgwAAJQODAAGLA4MAADQE3QAAjwRGAQGPBHMAATYEKwAAfQPj/wAdA+P/ATAC4/8A+wAFAQDTAAgCAQAACAIBNwCDAgHCAIMCAcIA.mgIAwQDJAgDBAOkCAcEADAMAwgA7AwDCAFIDAQAAUgMBNwDNAwHTAM0DAfsAzgQAMQLwBQAdA/AFAX8D8AUAOASpBQAiIQAAAAgCAA0ASgTVBQH4BNUEAZwF1QUBRgbVBQFGBpMDAdUFkwMB1QV3BQESBUgEAdsE.SAQBEAR3BQEQBJMDAZ4DkwMBngPVBQEIAC0D1QUBLQN3BQFiAncFAWICkwMB8AGTAwHwAXcFAScBdwUBJwHVBQFsCQAALQAAAEEAAADT/y0AAABCAAAAt/8tAAAARwAAAEsALQAAAEoAAAByAC0AAABPAAAAOQAt.AAAAUQAAAEsALQAAAFQAAABE/y0AAABWAAAAiP8tAAAAVwAAAK3/LQAAAFgAAACa/y0AAABZAAAADf8tAAAAbwAAACYALQAAAHYAAADJ/y0AAAB5AAAA3P8tAAAAwAAAANP/LQAAAMEAAADT/y0AAADCAAAA0/8t.AAAAwwAAANP/LQAAAMQAAADT/y0AAADSAAAAOQAtAAAA0wAAADkALQAAANQAAAA5AC0AAADVAAAAOQAtAAAA1gAAADkALQAAAN0AAAAN/y0AAADyAAAAJgAtAAAA8wAAACYALQAAAPQAAAAmAC0AAAD1AAAAJgAt.AAAA9gAAACYALQAAAP0AAADc/y0AAAD/AAAA3P8tAAAAAAEAANP/LQAAAAIBAADT/y0AAAAEAQAA0/8tAAAAHgEAAEsALQAAAGQBAABE/y0AAAB4AQAADf9BAAAALQAAANP/QQAAAC4AAADc/0EAAAA6AAAA3P9B.AAAAQQAAADkAQQAAAEMAAADc/0EAAABHAAAA3P9BAAAATwAAANz/QQAAAFEAAADc/0EAAABUAAAAYf9BAAAAVgAAAH3/QQAAAFcAAACQ/0EAAABZAAAAYf9BAAAAYwAAANz/QQAAAGQAAADc/0EAAABlAAAA3P9B.AAAAZgAAALf/QQAAAG8AAADc/0EAAABxAAAA3P9BAAAAdAAAANz/QQAAAHYAAACI/0EAAAB3AAAArf9BAAAAeQAAAHX/QQAAAKsAAAC3/0EAAADAAAAAOQBBAAAAwQAAADkAQQAAAMIAAAA5AEEAAADDAAAAOQBB.AAAAxAAAADkAQQAAAMcAAADc/0EAAADSAAAA3P9BAAAA0wAAANz/QQAAANQAAADc/0EAAADVAAAA3P9BAAAA1gAAANz/QQAAAN0AAABh/0EAAADnAAAA3P9BAAAA6AAAANz/QQAAAOkAAADc/0EAAADqAAAA3P9B.AAAA6wAAANz/QQAAAPIAAADc/0EAAADzAAAA3P9BAAAA9AAAANz/QQAAAPUAAADc/0EAAAD2AAAA3P9BAAAA/QAAAHX/QQAAAP8AAAB1/0EAAAAAAQAAOQBBAAAAAgEAADkAQQAAAAQBAAA5AEEAAAAGAQAA3P9B.AAAABwEAANz/QQAAAAgBAADc/0EAAAAJAQAA3P9BAAAACgEAANz/QQAAAAsBAADc/0EAAAAMAQAA3P9BAAAADQEAANz/QQAAAA8BAADc/0EAAAARAQAA3P9BAAAAEwEAANz/QQAAABUBAADc/0EAAAAXAQAA3P9B.AAAAGQEAANz/QQAAABsBAADc/0EAAAAcAQAA3P9BAAAAHgEAANz/QQAAACABAADc/0EAAABMAQAA3P9BAAAATQEAANz/QQAAAE4BAADc/0EAAABPAQAA3P9BAAAAUAEAANz/QQAAAFEBAADc/0EAAABiAQAAYf9B.AAAAYwEAANz/QQAAAGQBAABh/0EAAABlAQAA3P9BAAAAdAEAAJD/QQAAAHUBAACt/0EAAAB2AQAAYf9BAAAAdwEAAHX/QQAAAHgBAABh/0EAAAAcIAAA+P5BAAAAHSAAAAP/QQAAAB4gAAAvAEIAAABDAAAA3P9C.AAAARwAAANz/QgAAAE8AAADc/0IAAABTAAAA3P9CAAAAVgAAAMH/QgAAAFcAAAC3/0IAAABZAAAAkP9CAAAAqwAAAMH/QgAAALsAAADc/0IAAADHAAAA3P9CAAAA0gAAANz/QgAAANMAAADc/0IAAADUAAAA3P9C.AAAA1QAAANz/QgAAANYAAADc/0IAAADdAAAAkP9CAAAABgEAANz/QgAAAAgBAADc/0IAAAAKAQAA3P9CAAAADAEAANz/QgAAABwBAADc/0IAAAAeAQAA3P9CAAAAIAEAANz/QgAAACIBAADc/0IAAABMAQAA3P9C.AAAATgEAANz/QgAAAFABAADc/0IAAABaAQAA3P9CAAAAXAEAANz/QgAAAF4BAADc/0IAAABgAQAA3P9CAAAAdAEAALf/QgAAAHYBAACQ/0IAAAB4AQAAkP9CAAAAHCAAAJD/QgAAAB0gAACQ/0IAAAAeIAAArf9D.AAAAWQAAANz/QwAAAKsAAADc/0MAAAC7AAAA3P9DAAAA3QAAANz/QwAAAHYBAADc/0MAAAB4AQAA3P9DAAAAHSAAACYARAAAAEEAAADc/0QAAABWAAAA3P9EAAAAWQAAAJD/RAAAAKsAAADc/0QAAAC7AAAA3P9E.AAAAwAAAANz/RAAAAMEAAADc/0QAAADCAAAA3P9EAAAAwwAAANz/RAAAAMQAAADc/0QAAADdAAAAkP9EAAAAAAEAANz/RAAAAAIBAADc/0QAAAAEAQAA3P9EAAAAdgEAAJD/RAAAAHgBAACQ/0QAAAAcIAAA0/9E.AAAAHSAAAMn/RAAAAB4gAABE/0YAAAAuAAAAt/5GAAAAOgAAAGH/RgAAAEEAAABE/0YAAABTAAAA3P9GAAAAVAAAANz/RgAAAGEAAABE/0YAAABlAAAAkP9GAAAAaQAAAGv/RgAAAG8AAAC3/0YAAAByAAAAa/9G.AAAAdQAAAJD/RgAAAHkAAABE/0YAAADAAAAARP9GAAAAwQAAAET/RgAAAMIAAABE/0YAAADDAAAARP9GAAAAxAAAAET/RgAAAOAAAABE/0YAAADhAAAARP9GAAAA4gAAAET/RgAAAOMAAABE/0YAAADkAAAARP9G.AAAA5QAAAET/RgAAAOgAAACQ/0YAAADpAAAAkP9GAAAA6gAAAJD/RgAAAOsAAACQ/0YAAADyAAAAt/9GAAAA8wAAALf/RgAAAPQAAAC3/0YAAAD1AAAAt/9GAAAA9gAAALf/RgAAAPkAAACQ/0YAAAD6AAAAkP9G.AAAA+wAAAJD/RgAAAPwAAACQ/0YAAAD9AAAARP9GAAAA/wAAAET/RgAAAAABAABE/0YAAAABAQAARP9GAAAAAgEAAET/RgAAAAMBAABE/0YAAAAEAQAARP9GAAAABQEAAET/RgAAABMBAACQ/0YAAAAVAQAAkP9G.AAAAFwEAAJD/RgAAABkBAACQ/0YAAAAbAQAAkP9GAAAALwEAAGv/RgAAADMBAABr/0YAAABNAQAAt/9GAAAATwEAALf/RgAAAFEBAAC3/0YAAABVAQAAa/9GAAAAVwEAAGv/RgAAAFkBAABr/0YAAABaAQAA3P9G.AAAAXAEAANz/RgAAAF4BAADc/0YAAABgAQAA3P9GAAAAYgEAANz/RgAAAGQBAADc/0YAAABmAQAA3P9GAAAAaQEAAJD/RgAAAGsBAACQ/0YAAABtAQAAkP9GAAAAbwEAAJD/RgAAAHEBAACQ/0YAAABzAQAAkP9G.AAAAdwEAAET/RgAAABwgAADT/0YAAAAeIAAAiP5HAAAAVAAAALf/RwAAAFkAAACa/0cAAACrAAAA3P9HAAAAuwAAANz/RwAAAN0AAACa/0cAAABkAQAAt/9HAAAAeAEAAJr/RwAAABwgAADT/0cAAAAdIAAA0/9H.AAAAHiAAAMn/SAAAAC4AAADc/0gAAAAcIAAAt/9IAAAAHSAAAMH/SAAAAB4gAAC3/0oAAAAtAAAAt/9KAAAAQQAAANz/SgAAAKsAAADc/0oAAAC7AAAA3P9KAAAAwAAAANz/SgAAAMEAAADc/0oAAADCAAAA3P9K.AAAAwwAAANz/SgAAAMQAAADc/0oAAAAcIAAAt/9KAAAAHSAAAMH/SgAAAB4gAACQ/0sAAAAtAAAAKf9LAAAAQQAAANz/SwAAAEMAAACQ/0sAAABPAAAAkP9LAAAAVAAAAGH/SwAAAFUAAADJ/0sAAABXAAAAt/9L.AAAAWQAAALf/SwAAAGEAAADc/0sAAABlAAAAmv9LAAAAbwAAAJr/SwAAAHUAAACa/0sAAAB5AAAAa/9LAAAAqwAAAH3/SwAAAMAAAADc/0sAAADBAAAA3P9LAAAAwgAAANz/SwAAAMMAAADc/0sAAADEAAAA3P9L.AAAAxwAAAJD/SwAAANIAAACQ/0sAAADTAAAAkP9LAAAA1AAAAJD/SwAAANUAAACQ/0sAAADWAAAAkP9LAAAA2QAAAMn/SwAAANoAAADJ/0sAAADbAAAAyf9LAAAA3AAAAMn/SwAAAN0AAAC3/0sAAADgAAAA3P9L.AAAA4QAAANz/SwAAAOIAAADc/0sAAADjAAAA3P9LAAAA5AAAANz/SwAAAOUAAADc/0sAAADoAAAAmv9LAAAA6QAAAJr/SwAAAOoAAACa/0sAAADrAAAAmv9LAAAA8gAAAJr/SwAAAPMAAACa/0sAAAD0AAAAmv9L.AAAA9QAAAJr/SwAAAPYAAACa/0sAAAD5AAAAmv9LAAAA+gAAAJr/SwAAAPsAAACa/0sAAAD8AAAAmv9LAAAA/QAAAGv/SwAAAP8AAABr/0sAAAAGAQAAkP9LAAAADAEAAJD/SwAAABsBAACa/0sAAABkAQAAYf9L.AAAAbgEAAMn/SwAAAG8BAACa/0sAAAB4AQAAt/9LAAAAHCAAAMH/SwAAAB0gAADB/0wAAAAtAAAA3P9MAAAAQQAAAC8ATAAAAE8AAAC3/0wAAABUAAAA5v5MAAAAVQAAAJr/TAAAAFYAAAAf/0wAAABXAAAARP9M.AAAAWQAAAPD+TAAAAGUAAADc/0wAAABvAAAA3P9MAAAAdQAAANz/TAAAAHkAAABE/0wAAADAAAAALwBMAAAAwQAAAC8ATAAAAMIAAAAvAEwAAADDAAAALwBMAAAAxAAAAC8ATAAAANIAAAC3/0wAAADTAAAAt/9M.AAAA1AAAALf/TAAAANUAAAC3/0wAAADWAAAAt/9MAAAA2QAAAJr/TAAAANoAAACa/0wAAADbAAAAmv9MAAAA3AAAAJr/TAAAAN0AAADw/kwAAADoAAAA3P9MAAAA6QAAANz/TAAAAOoAAADc/0wAAADrAAAA3P9M.AAAA8gAAANz/TAAAAPMAAADc/0wAAAD0AAAA3P9MAAAA9QAAANz/TAAAAPYAAADc/0wAAAD5AAAA3P9MAAAA+gAAANz/TAAAAPsAAADc/0wAAAD8AAAA3P9MAAAA/QAAAET/TAAAAP8AAABE/0wAAAAbAQAA3P9M.AAAAZAEAAOb+TAAAAG4BAACa/0wAAABvAQAA3P9MAAAAeAEAAPD+TAAAABwgAABh/kwAAAAdIAAA5v1PAAAALQAAADkATwAAAC4AAACt/08AAAA6AAAA3P9PAAAAQQAAANz/TwAAAFYAAADc/08AAABYAAAAff9P.AAAAWQAAAJD/TwAAAKsAAADc/08AAADAAAAA3P9PAAAAwQAAANz/TwAAAMIAAADc/08AAADDAAAA3P9PAAAAxAAAANz/TwAAAN0AAACQ/08AAAB4AQAAkP9PAAAAHCAAANP/TwAAAB0gAADc/08AAAAeIAAARP9Q.AAAALQAAANP/UAAAAC4AAADB/lAAAABBAAAAff9QAAAAWQAAANP/UAAAAGEAAACk/1AAAABlAAAAt/9QAAAAaQAAANP/UAAAAG4AAADc/1AAAABvAAAAt/9QAAAAcgAAANz/UAAAAHMAAADc/1AAAAB1AAAA3P9Q.AAAAqwAAANz/UAAAAMAAAAB9/1AAAADBAAAAff9QAAAAwgAAAH3/UAAAAMMAAAB9/1AAAADEAAAAff9QAAAA3QAAANP/UAAAAOAAAACk/1AAAADhAAAApP9QAAAA4gAAAKT/UAAAAOMAAACk/1AAAADkAAAApP9Q.AAAA5QAAAKT/UAAAAOgAAAC3/1AAAADpAAAAt/9QAAAA6gAAALf/UAAAAOsAAAC3/1AAAADxAAAA3P9QAAAA8gAAALf/UAAAAPMAAAC3/1AAAAD0AAAAt/9QAAAA9QAAALf/UAAAAPYAAAC3/1AAAAD5AAAA3P9Q.AAAA+gAAANz/UAAAAPsAAADc/1AAAAD8AAAA3P9QAAAAGwEAALf/UAAAAEgBAADc/1AAAABVAQAA3P9QAAAAWQEAANz/UAAAAF8BAADc/1AAAABhAQAA3P9QAAAAbwEAANz/UAAAAHgBAADT/1AAAAAcIAAAJgBQ.AAAAHSAAACYAUAAAAB4gAAC3/lEAAAAtAAAAOQBRAAAAHCAAANP/UQAAAB0gAADc/1EAAAAeIAAAff9SAAAALQAAAK3/UgAAAC4AAAC3/1IAAAA6AAAAwf9SAAAAQQAAAK3/UgAAAEMAAACa/1IAAABUAAAAa/9S.AAAAVgAAAJD/UgAAAFcAAACt/1IAAABZAAAAff9SAAAAYQAAANP/UgAAAGUAAACk/1IAAABvAAAApP9SAAAAdQAAAKT/UgAAAHkAAACQ/1IAAACrAAAAkP9SAAAAuwAAANz/UgAAAMAAAACt/1IAAADBAAAArf9S.AAAAwgAAAK3/UgAAAMMAAACt/1IAAADEAAAArf9SAAAAxwAAAJr/UgAAAN0AAAB9/1IAAADgAAAA0/9SAAAA4QAAANP/UgAAAOIAAADT/1IAAADjAAAA0/9SAAAA5AAAANP/UgAAAOUAAADT/1IAAADoAAAApP9S.AAAA6QAAAKT/UgAAAOoAAACk/1IAAADrAAAApP9SAAAA8gAAAKT/UgAAAPMAAACk/1IAAAD0AAAApP9SAAAA9QAAAKT/UgAAAPYAAACk/1IAAAD5AAAApP9SAAAA+gAAAKT/UgAAAPsAAACk/1IAAAD8AAAApP9S.AAAA/QAAAJD/UgAAAP8AAACQ/1IAAAAGAQAAmv9SAAAADAEAAJr/UgAAABsBAACk/1IAAABkAQAAa/9SAAAAbwEAAKT/UgAAAHgBAAB9/1IAAAAcIAAAa/9SAAAAHSAAAH3/UgAAAB4gAADc/1MAAABBAAAAJgBT.AAAAwAAAACYAUwAAAMEAAAAmAFMAAADCAAAAJgBTAAAAwwAAACYAUwAAAMQAAAAmAFQAAAAtAAAARP9UAAAALgAAAA3/VAAAADoAAAAf/1QAAABBAAAAYf9UAAAAQwAAAIj/VAAAAFQAAADc/1QAAABhAAAArf5U.AAAAYwAAAKT+VAAAAGUAAACk/lQAAABpAAAAwf9UAAAAbwAAAKT+VAAAAHIAAADT/lQAAABzAAAArf5UAAAAdQAAAMn+VAAAAHcAAACt/lQAAAB5AAAAwf5UAAAAqwAAAET/VAAAALsAAACQ/1QAAADAAAAAYf9U.AAAAwQAAAGH/VAAAAMIAAABh/1QAAADDAAAAYf9UAAAAxAAAAGH/VAAAAMcAAACI/1QAAADgAAAAEf9UAAAA4QAAAK3+VAAAAOIAAAAR/1QAAADjAAAAEf9UAAAA5AAAABH/VAAAAOUAAAAR/1QAAADnAAAApP5U.AAAA6AAAAOD+VAAAAOkAAACk/lQAAADqAAAA4P5UAAAA6wAAAOD+VAAAAPIAAAD0/lQAAADzAAAApP5UAAAA9AAAAPT+VAAAAPUAAAD0/lQAAAD2AAAA9P5UAAAA+QAAAOf+VAAAAPoAAADJ/lQAAAD7AAAA5/5U.AAAA/AAAAOf+VAAAAP0AAADB/lQAAAD/AAAAwf5UAAAABgEAAIj/VAAAAAcBAACk/lQAAAAMAQAAiP9UAAAADQEAAKT+VAAAABsBAACk/lQAAABVAQAA0/5UAAAAWQEAANP+VAAAAF8BAACt/lQAAABhAQAArf5U.AAAAZAEAANz/VAAAAG8BAADJ/lQAAAAdIAAA0/9UAAAAHiAAAPj+VQAAAFoAAADc/1UAAAB9AQAA3P9WAAAALQAAAIj/VgAAAC4AAAD4/lYAAAA6AAAAWf9WAAAAQQAAAH3/VgAAAE8AAADc/1YAAABhAAAAYf9W.AAAAZQAAAGH/VgAAAGkAAADT/1YAAABvAAAAYf9WAAAAdQAAAHX/VgAAAHkAAADJ/1YAAACrAAAATv9WAAAAuwAAAJD/VgAAAMAAAAB9/1YAAADBAAAAff9WAAAAwgAAAH3/VgAAAMMAAAB9/1YAAADEAAAAff9W.AAAA0gAAANz/VgAAANMAAADc/1YAAADUAAAA3P9WAAAA1QAAANz/VgAAANYAAADc/1YAAADgAAAAYf9WAAAA4QAAAGH/VgAAAOIAAABh/1YAAADjAAAAYf9WAAAA5AAAAGH/VgAAAOUAAABh/1YAAADoAAAAYf9W.AAAA6QAAAGH/VgAAAOoAAABh/1YAAADrAAAAYf9WAAAA8gAAAGH/VgAAAPMAAABh/1YAAAD0AAAAYf9WAAAA9QAAAGH/VgAAAPYAAABh/1YAAAD5AAAAdf9WAAAA+gAAAHX/VgAAAPsAAAB1/1YAAAD8AAAAdf9W.AAAA/QAAAMn/VgAAAP8AAADJ/1YAAAAbAQAAYf9WAAAAbwEAAHX/VgAAAB4gAADm/lcAAAAtAAAArf9XAAAALgAAABX/VwAAADoAAACI/1cAAABBAAAAkP9XAAAAYQAAAH3/VwAAAGUAAACI/1cAAABpAAAA0/9X.AAAAbwAAAIj/VwAAAHIAAACk/1cAAAB1AAAAt/9XAAAAeQAAANz/VwAAAKsAAACQ/1cAAAC7AAAA3P9XAAAAwAAAAJD/VwAAAMEAAACQ/1cAAADCAAAAkP9XAAAAwwAAAJD/VwAAAMQAAACQ/1cAAADgAAAAff9X.AAAA4QAAAH3/VwAAAOIAAAB9/1cAAADjAAAAff9XAAAA5AAAAH3/VwAAAOUAAAB9/1cAAADoAAAAiP9XAAAA6QAAAIj/VwAAAOoAAACI/1cAAADrAAAAiP9XAAAA8gAAAIj/VwAAAPMAAACI/1cAAAD0AAAAiP9X.AAAA9QAAAIj/VwAAAPYAAACI/1cAAAD5AAAAt/9XAAAA+gAAALf/VwAAAPsAAAC3/1cAAAD8AAAAt/9XAAAA/QAAANz/VwAAAP8AAADc/1cAAAAbAQAAiP9XAAAAVQEAAKT/VwAAAFkBAACk/1cAAABvAQAAt/9X.AAAAHCAAANz/VwAAAB4gAAD4/lgAAAAtAAAAmv9YAAAAQwAAAGv/WAAAAE8AAAB9/1gAAABUAAAA3P9YAAAAZQAAAKT/WAAAAKsAAACQ/1gAAADHAAAAa/9YAAAA0gAAAH3/WAAAANMAAAB9/1gAAADUAAAAff9Y.AAAA1QAAAH3/WAAAANYAAAB9/1gAAADoAAAApP9YAAAA6QAAAKT/WAAAAOoAAACk/1gAAADrAAAApP9YAAAABgEAAGv/WAAAAAwBAABr/1gAAAAbAQAApP9YAAAAZAEAANz/WAAAABwgAABh/1gAAAAdIAAArf9Y.AAAAHiAAANP/WQAAAC0AAAAN/1kAAAAuAAAAYf5ZAAAAOgAAAPD+WQAAAEEAAABh/1kAAABDAAAAkP9ZAAAATwAAAJD/WQAAAGEAAADm/lkAAABlAAAA8P5ZAAAAaQAAALf/WQAAAG8AAADw/lkAAAB1AAAAFf9Z.AAAAqwAAAB//WQAAALsAAABr/1kAAADAAAAAYf9ZAAAAwQAAAGH/WQAAAMIAAABh/1kAAADDAAAAYf9ZAAAAxAAAAGH/WQAAAMcAAACQ/1kAAADSAAAAkP9ZAAAA0wAAAJD/WQAAANQAAACQ/1kAAADVAAAAkP9Z.AAAA1gAAAJD/WQAAAOAAAADm/lkAAADhAAAA5v5ZAAAA4gAAAOb+WQAAAOMAAADm/lkAAADkAAAA5v5ZAAAA5QAAAOb+WQAAAOgAAADw/lkAAADpAAAA8P5ZAAAA6gAAAPD+WQAAAOsAAADw/lkAAADyAAAA8P5Z.AAAA8wAAAPD+WQAAAPQAAADw/lkAAAD1AAAA8P5ZAAAA9gAAAPD+WQAAAPkAAAAV/1kAAAD6AAAAFf9ZAAAA+wAAABX/WQAAAPwAAAAV/1kAAAAGAQAAkP9ZAAAADAEAAJD/WQAAABsBAADw/lkAAABvAQAAFf9Z.AAAAHCAAAJD/WQAAAB0gAADc/1kAAAAeIAAA+P5aAAAALQAAANz/WgAAABwgAADc/1oAAAAdIAAA3P9aAAAAHiAAANz/ZQAAAHgAAADc/2YAAAAtAAAAkP9mAAAALgAAAGv/ZgAAADoAAAC3/2YAAAB0AAAA3P9m.AAAAdwAAANz/ZgAAAHkAAADc/2YAAACrAAAAt/9mAAAAuwAAANz/ZgAAAP0AAADc/2YAAAD/AAAA3P9mAAAAZQEAANz/ZgAAABwgAABBAGYAAAAeIAAAFf9rAAAAYQAAANz/awAAAGUAAAC3/2sAAABvAAAAt/9r.AAAAdQAAAMH/awAAAHkAAAC3/2sAAADgAAAA3P9rAAAA4QAAANz/awAAAOIAAADc/2sAAADjAAAA3P9rAAAA5AAAANz/awAAAOUAAADc/2sAAADoAAAAt/9rAAAA6QAAALf/awAAAOoAAAC3/2sAAADrAAAAt/9r.AAAA8gAAALf/awAAAPMAAAC3/2sAAAD0AAAAt/9rAAAA9QAAALf/awAAAPYAAAC3/2sAAAD5AAAAwf9rAAAA+gAAAMH/awAAAPsAAADB/2sAAAD8AAAAwf9rAAAA/QAAALf/awAAAP8AAAC3/2sAAAAbAQAAt/9r.AAAAbwEAAMH/bgAAABwgAABr/24AAAAdIAAAkP9uAAAAHiAAAKT/bwAAAC0AAAAmAG8AAAAuAAAA3P9vAAAAeAAAAMH/bwAAABwgAABr/28AAAAdIAAAt/9vAAAAHiAAAH3/cgAAAC0AAAB9/3IAAAAuAAAARP9y.AAAAOgAAANz/cgAAAGMAAADT/3IAAABkAAAA3P9yAAAAZQAAANP/cgAAAGcAAADc/3IAAABoAAAA3P9yAAAAbQAAANz/cgAAAG4AAADc/3IAAABvAAAA0/9yAAAAcQAAANz/cgAAAHIAAADc/3IAAAB4AAAAyf9y.AAAAqwAAALf/cgAAAOcAAADT/3IAAADoAAAA0/9yAAAA6QAAANP/cgAAAOoAAADT/3IAAADrAAAA0/9yAAAA8QAAANz/cgAAAPIAAADT/3IAAADzAAAA0/9yAAAA9AAAANP/cgAAAPUAAADT/3IAAAD2AAAA0/9y.AAAABwEAANP/cgAAAA0BAADT/3IAAAAPAQAASAByAAAAGwEAANP/cgAAAB8BAADc/3IAAABIAQAA3P9yAAAAVQEAANz/cgAAAFkBAADc/3IAAAAdIAAAVgByAAAAHiAAAMn+dgAAAC0AAADJ/3YAAAAuAAAAYf92.AAAAOgAAAJD/dgAAAKsAAADc/3YAAAC7AAAA3P92AAAAHSAAANz/dgAAAB4gAADw/ncAAAAuAAAARP93AAAAOgAAAJD/dwAAAKsAAADc/3cAAAC7AAAA3P93AAAAHiAAACn/eAAAAGMAAADc/3gAAABlAAAAwf94.AAAAbwAAAMH/eAAAAOcAAADc/3gAAADoAAAAwf94AAAA6QAAAMH/eAAAAOoAAADB/3gAAADrAAAAwf94AAAA8gAAAMH/eAAAAPMAAADB/3gAAAD0AAAAwf94AAAA9QAAAMH/eAAAAPYAAADB/3gAAAAHAQAA3P94.AAAADQEAANz/eAAAABsBAADB/3kAAAAtAAAA3P95AAAALgAAANz+eQAAADoAAABr/3kAAACrAAAA3P95AAAAuwAAANz/eQAAAB4gAADT/qsAAABCAAAA3P+rAAAAQwAAANz/qwAAAEQAAADc/6sAAABHAAAA3P+r.AAAASgAAANz/qwAAAFQAAACQ/6sAAABWAAAAkP+rAAAAVwAAANz/qwAAAFkAAABr/6sAAAB2AAAA3P+rAAAAdwAAANz/qwAAAHkAAADc/6sAAADGAAAAlwCrAAAAxwAAANz/qwAAAN0AAABr/6sAAAD9AAAA3P+r.AAAA/wAAANz/qwAAAAYBAADc/6sAAAAMAQAA3P+rAAAADgEAANz/qwAAAB4BAADc/6sAAABkAQAAkP+rAAAAeAEAAGv/uwAAAEEAAAC3/7sAAABCAAAAt/+7AAAAQwAAANz/uwAAAEQAAADc/7sAAABKAAAA3P+7.AAAATwAAANz/uwAAAFQAAABE/7sAAABWAAAATv+7AAAAVwAAAJD/uwAAAFgAAACQ/7sAAABZAAAAH/+7AAAAdgAAANz/uwAAAHcAAADc/7sAAAB5AAAA3P+7AAAAwAAAALf/uwAAAMEAAAC3/7sAAADCAAAAt/+7.AAAAwwAAALf/uwAAAMQAAAC3/7sAAADHAAAA3P+7AAAA0gAAANz/uwAAANMAAADc/7sAAADUAAAA3P+7AAAA1QAAANz/uwAAANYAAADc/7sAAADdAAAAH/+7AAAA/QAAANz/uwAAAP8AAADc/7sAAAAGAQAA3P+7.AAAADAEAANz/uwAAAA4BAADc/7sAAABkAQAARP+7AAAAeAEAAB//wAAAAC0AAADT/8AAAAAuAAAA3P/AAAAAOgAAANz/wAAAAEEAAAA5AMAAAABDAAAA3P/AAAAARwAAANz/wAAAAE8AAADc/8AAAABRAAAA3P/A.AAAAVAAAAGH/wAAAAFYAAAB9/8AAAABXAAAAkP/AAAAAWQAAAGH/wAAAAGMAAADc/8AAAABkAAAA3P/AAAAAZQAAANz/wAAAAGYAAAC3/8AAAABvAAAA3P/AAAAAcQAAANz/wAAAAHQAAADc/8AAAAB2AAAAiP/A.AAAAdwAAAK3/wAAAAHkAAAB1/8AAAACrAAAAt//AAAAAwAAAADkAwAAAAMEAAAA5AMAAAADCAAAAOQDAAAAAwwAAADkAwAAAAMQAAAA5AMAAAADHAAAA3P/AAAAA0gAAANz/wAAAANMAAADc/8AAAADUAAAA3P/A.AAAA1QAAANz/wAAAANYAAADc/8AAAADdAAAAYf/AAAAA5wAAANz/wAAAAOgAAADc/8AAAADpAAAA3P/AAAAA6gAAANz/wAAAAOsAAADc/8AAAADyAAAA3P/AAAAA8wAAANz/wAAAAPQAAADc/8AAAAD1AAAA3P/A.AAAA9gAAANz/wAAAAP0AAAB1/8AAAAD/AAAAdf/AAAAAAAEAADkAwAAAAAIBAAA5AMAAAAAEAQAAOQDAAAAABgEAANz/wAAAAAcBAADc/8AAAAAIAQAA3P/AAAAACgEAANz/wAAAAAsBAADc/8AAAAAMAQAA3P/A.AAAADQEAANz/wAAAAA8BAADc/8AAAAATAQAA3P/AAAAAFQEAANz/wAAAABcBAADc/8AAAAAZAQAA3P/AAAAAGwEAANz/wAAAABwBAADc/8AAAAAeAQAA3P/AAAAAIAEAANz/wAAAAEwBAADc/8AAAABNAQAA3P/A.AAAATgEAANz/wAAAAE8BAADc/8AAAABQAQAA3P/AAAAAUQEAANz/wAAAAGIBAABh/8AAAABjAQAA3P/AAAAAZAEAAGH/wAAAAGUBAADc/8AAAAB0AQAAkP/AAAAAdQEAAK3/wAAAAHYBAABh/8AAAAB3AQAAdf/A.AAAAeAEAAGH/wAAAABwgAAD4/sAAAAAdIAAAA//AAAAAHiAAAC8AwQAAAC0AAADT/8EAAAAuAAAA3P/BAAAAOgAAANz/wQAAAEEAAAA5AMEAAABDAAAA3P/BAAAARwAAANz/wQAAAE8AAADc/8EAAABRAAAA3P/B.AAAAVAAAAGH/wQAAAFYAAAB9/8EAAABXAAAAkP/BAAAAWQAAAGH/wQAAAGMAAADc/8EAAABkAAAA3P/BAAAAZQAAANz/wQAAAGYAAAC3/8EAAABvAAAA3P/BAAAAcQAAANz/wQAAAHQAAADc/8EAAAB2AAAAiP/B.AAAAdwAAAK3/wQAAAHkAAAB1/8EAAACrAAAAt//BAAAAwAAAADkAwQAAAMEAAAA5AMEAAADCAAAAOQDBAAAAwwAAADkAwQAAAMQAAAA5AMEAAADHAAAA3P/BAAAA0gAAANz/wQAAANMAAADc/8EAAADUAAAA3P/B.AAAA1QAAANz/wQAAANYAAADc/8EAAADdAAAAYf/BAAAA5wAAANz/wQAAAOgAAADc/8EAAADpAAAA3P/BAAAA6gAAANz/wQAAAOsAAADc/8EAAADyAAAA3P/BAAAA8wAAANz/wQAAAPQAAADc/8EAAAD1AAAA3P/B.AAAA9gAAANz/wQAAAP0AAAB1/8EAAAD/AAAAdf/BAAAAAAEAADkAwQAAAAIBAAA5AMEAAAAEAQAAOQDBAAAABgEAANz/wQAAAAcBAADc/8EAAAAIAQAA3P/BAAAACgEAANz/wQAAAAsBAADc/8EAAAAMAQAA3P/B.AAAADQEAANz/wQAAAA8BAADc/8EAAAATAQAA3P/BAAAAFQEAANz/wQAAABcBAADc/8EAAAAZAQAA3P/BAAAAGwEAANz/wQAAABwBAADc/8EAAAAeAQAA3P/BAAAAIAEAANz/wQAAAEwBAADc/8EAAABNAQAA3P/B.AAAATgEAANz/wQAAAE8BAADc/8EAAABQAQAA3P/BAAAAUQEAANz/wQAAAGIBAABh/8EAAABjAQAA3P/BAAAAZAEAAGH/wQAAAGUBAADc/8EAAAB0AQAAkP/BAAAAdQEAAK3/wQAAAHYBAABh/8EAAAB3AQAAdf/B.AAAAeAEAAGH/wQAAABwgAAD4/sEAAAAdIAAAA//BAAAAHiAAAC8AwgAAAC0AAADT/8IAAAAuAAAA3P/CAAAAOgAAANz/wgAAAEEAAAA5AMIAAABDAAAA3P/CAAAARwAAANz/wgAAAE8AAADc/8IAAABRAAAA3P/C.AAAAVAAAAGH/wgAAAFYAAAB9/8IAAABXAAAAkP/CAAAAWQAAAGH/wgAAAGMAAADc/8IAAABkAAAA3P/CAAAAZQAAANz/wgAAAGYAAAC3/8IAAABvAAAA3P/CAAAAcQAAANz/wgAAAHQAAADc/8IAAAB2AAAAiP/C.AAAAdwAAAK3/wgAAAHkAAAB1/8IAAACrAAAAt//CAAAAwAAAADkAwgAAAMEAAAA5AMIAAADCAAAAOQDCAAAAwwAAADkAwgAAAMQAAAA5AMIAAADHAAAA3P/CAAAA0gAAANz/wgAAANMAAADc/8IAAADUAAAA3P/C.AAAA1QAAANz/wgAAANYAAADc/8IAAADdAAAAYf/CAAAA5wAAANz/wgAAAOgAAADc/8IAAADpAAAA3P/CAAAA6gAAANz/wgAAAOsAAADc/8IAAADyAAAA3P/CAAAA8wAAANz/wgAAAPQAAADc/8IAAAD1AAAA3P/C.AAAA9gAAANz/wgAAAP0AAAB1/8IAAAD/AAAAdf/CAAAAAAEAADkAwgAAAAIBAAA5AMIAAAAEAQAAOQDCAAAABgEAANz/wgAAAAcBAADc/8IAAAAIAQAA3P/CAAAACgEAANz/wgAAAAsBAADc/8IAAAAMAQAA3P/C.AAAADQEAANz/wgAAAA8BAADc/8IAAAATAQAA3P/CAAAAFQEAANz/wgAAABcBAADc/8IAAAAZAQAA3P/CAAAAGwEAANz/wgAAABwBAADc/8IAAAAeAQAA3P/CAAAAIAEAANz/wgAAAEwBAADc/8IAAABNAQAA3P/C.AAAATgEAANz/wgAAAE8BAADc/8IAAABQAQAA3P/CAAAAUQEAANz/wgAAAGIBAABh/8IAAABjAQAA3P/CAAAAZAEAAGH/wgAAAGUBAADc/8IAAAB0AQAAkP/CAAAAdQEAAK3/wgAAAHYBAABh/8IAAAB3AQAAdf/C.AAAAeAEAAGH/wgAAABwgAAD4/sIAAAAdIAAAA//CAAAAHiAAAC8AwwAAAC0AAADT/8MAAAAuAAAA3P/DAAAAOgAAANz/wwAAAEEAAAA5AMMAAABDAAAA3P/DAAAARwAAANz/wwAAAE8AAADc/8MAAABRAAAA3P/D.AAAAVAAAAGH/wwAAAFYAAAB9/8MAAABXAAAAkP/DAAAAWQAAAGH/wwAAAGMAAADc/8MAAABkAAAA3P/DAAAAZQAAANz/wwAAAGYAAAC3/8MAAABvAAAA3P/DAAAAcQAAANz/wwAAAHQAAADc/8MAAAB2AAAAiP/D.AAAAdwAAAK3/wwAAAHkAAAB1/8MAAACrAAAAt//DAAAAwAAAADkAwwAAAMEAAAA5AMMAAADCAAAAOQDDAAAAwwAAADkAwwAAAMQAAAA5AMMAAADHAAAA3P/DAAAA0gAAANz/wwAAANMAAADc/8MAAADUAAAA3P/D.AAAA1QAAANz/wwAAANYAAADc/8MAAADdAAAAYf/DAAAA5wAAANz/wwAAAOgAAADc/8MAAADpAAAA3P/DAAAA6gAAANz/wwAAAOsAAADc/8MAAADyAAAA3P/DAAAA8wAAANz/wwAAAPQAAADc/8MAAAD1AAAA3P/D.AAAA9gAAANz/wwAAAP0AAAB1/8MAAAD/AAAAdf/DAAAAAAEAADkAwwAAAAIBAAA5AMMAAAAEAQAAOQDDAAAABgEAANz/wwAAAAcBAADc/8MAAAAIAQAA3P/DAAAACgEAANz/wwAAAAsBAADc/8MAAAAMAQAA3P/D.AAAADQEAANz/wwAAAA8BAADc/8MAAAATAQAA3P/DAAAAFQEAANz/wwAAABcBAADc/8MAAAAZAQAA3P/DAAAAGwEAANz/wwAAABwBAADc/8MAAAAeAQAA3P/DAAAAIAEAANz/wwAAAEwBAADc/8MAAABNAQAA3P/D.AAAATgEAANz/wwAAAE8BAADc/8MAAABQAQAA3P/DAAAAUQEAANz/wwAAAGIBAABh/8MAAABjAQAA3P/DAAAAZAEAAGH/wwAAAGUBAADc/8MAAAB0AQAAkP/DAAAAdQEAAK3/wwAAAHYBAABh/8MAAAB3AQAAdf/D.AAAAeAEAAGH/wwAAABwgAAD4/sMAAAAdIAAAA//DAAAAHiAAAC8AxAAAAC0AAADT/8QAAAAuAAAA3P/EAAAAOgAAANz/xAAAAEEAAAA5AMQAAABDAAAA3P/EAAAARwAAANz/xAAAAE8AAADc/8QAAABRAAAA3P/E.AAAAVAAAAGH/xAAAAFYAAAB9/8QAAABXAAAAkP/EAAAAWQAAAGH/xAAAAGMAAADc/8QAAABkAAAA3P/EAAAAZQAAANz/xAAAAGYAAAC3/8QAAABvAAAA3P/EAAAAcQAAANz/xAAAAHQAAADc/8QAAAB2AAAAiP/E.AAAAdwAAAK3/xAAAAHkAAAB1/8QAAACrAAAAt//EAAAAwAAAADkAxAAAAMEAAAA5AMQAAADCAAAAOQDEAAAAwwAAADkAxAAAAMQAAAA5AMQAAADHAAAA3P/EAAAA0gAAANz/xAAAANMAAADc/8QAAADUAAAA3P/E.AAAA1QAAANz/xAAAANYAAADc/8QAAADdAAAAYf/EAAAA5wAAANz/xAAAAOgAAADc/8QAAADpAAAA3P/EAAAA6gAAANz/xAAAAOsAAADc/8QAAADyAAAA3P/EAAAA8wAAANz/xAAAAPQAAADc/8QAAAD1AAAA3P/E.AAAA9gAAANz/xAAAAP0AAAB1/8QAAAD/AAAAdf/EAAAAAAEAADkAxAAAAAIBAAA5AMQAAAAEAQAAOQDEAAAABgEAANz/xAAAAAcBAADc/8QAAAAIAQAA3P/EAAAACgEAANz/xAAAAAsBAADc/8QAAAAMAQAA3P/E.AAAADQEAANz/xAAAAA8BAADc/8QAAAATAQAA3P/EAAAAFQEAANz/xAAAABcBAADc/8QAAAAZAQAA3P/EAAAAGwEAANz/xAAAABwBAADc/8QAAAAeAQAA3P/EAAAAIAEAANz/xAAAAEwBAADc/8QAAABNAQAA3P/E.AAAATgEAANz/xAAAAE8BAADc/8QAAABQAQAA3P/EAAAAUQEAANz/xAAAAGIBAABh/8QAAABjAQAA3P/EAAAAZAEAAGH/xAAAAGUBAADc/8QAAAB0AQAAkP/EAAAAdQEAAK3/xAAAAHYBAABh/8QAAAB3AQAAdf/E.AAAAeAEAAGH/xAAAABwgAAD4/sQAAAAdIAAAA//EAAAAHiAAAC8AxgAAABwgAACt/8YAAAAdIAAApP/GAAAAHiAAAJD/xwAAAFkAAADc/8cAAACrAAAA3P/HAAAAuwAAANz/xwAAAN0AAADc/8cAAAB4AQAA3P/H.AAAAHSAAACYA0AAAAEEAAADc/9AAAABWAAAA3P/QAAAAWQAAAJD/0AAAAKsAAADc/9AAAAC7AAAA3P/QAAAAwAAAANz/0AAAAMEAAADc/9AAAADCAAAA3P/QAAAAwwAAANz/0AAAAMQAAADc/9AAAADdAAAAkP/Q.AAAAAAEAANz/0AAAAAIBAADc/9AAAAAEAQAA3P/QAAAAdgEAAJD/0AAAAHgBAACQ/9AAAAAcIAAA0//QAAAAHSAAAMn/0AAAAB4gAABE/9IAAAAtAAAAOQDSAAAALgAAAK3/0gAAADoAAADc/9IAAABBAAAA3P/S.AAAAVgAAANz/0gAAAFgAAAB9/9IAAABZAAAAkP/SAAAAqwAAANz/0gAAAMAAAADc/9IAAADBAAAA3P/SAAAAwgAAANz/0gAAAMMAAADc/9IAAADEAAAA3P/SAAAA3QAAAJD/0gAAAHgBAACQ/9IAAAAcIAAA0//S.AAAAHSAAANz/0gAAAB4gAABE/9MAAAAtAAAAOQDTAAAALgAAAK3/0wAAADoAAADc/9MAAABBAAAA3P/TAAAAVgAAANz/0wAAAFgAAAB9/9MAAABZAAAAkP/TAAAAqwAAANz/0wAAAMAAAADc/9MAAADBAAAA3P/T.AAAAwgAAANz/0wAAAMMAAADc/9MAAADEAAAA3P/TAAAA3QAAAJD/0wAAAHgBAACQ/9MAAAAcIAAA0//TAAAAHSAAANz/0wAAAB4gAABE/9QAAAAtAAAAOQDUAAAALgAAAK3/1AAAADoAAADc/9QAAABBAAAA3P/U.AAAAVgAAANz/1AAAAFgAAAB9/9QAAABZAAAAkP/UAAAAqwAAANz/1AAAAMAAAADc/9QAAADBAAAA3P/UAAAAwgAAANz/1AAAAMMAAADc/9QAAADEAAAA3P/UAAAA3QAAAJD/1AAAAHgBAACQ/9QAAAAcIAAA0//U.AAAAHSAAANz/1AAAAB4gAABE/9UAAAAtAAAAOQDVAAAALgAAAK3/1QAAADoAAADc/9UAAABBAAAA3P/VAAAAVgAAANz/1QAAAFgAAAB9/9UAAABZAAAAkP/VAAAAqwAAANz/1QAAAMAAAADc/9UAAADBAAAA3P/V.AAAAwgAAANz/1QAAAMMAAADc/9UAAADEAAAA3P/VAAAA3QAAAJD/1QAAAHgBAACQ/9UAAAAcIAAA0//VAAAAHSAAANz/1QAAAB4gAABE/9YAAAAtAAAAOQDWAAAALgAAAK3/1gAAADoAAADc/9YAAABBAAAA3P/W.AAAAVgAAANz/1gAAAFgAAAB9/9YAAABZAAAAkP/WAAAAqwAAANz/1gAAAMAAAADc/9YAAADBAAAA3P/WAAAAwgAAANz/1gAAAMMAAADc/9YAAADEAAAA3P/WAAAA3QAAAJD/1gAAAHgBAACQ/9YAAAAcIAAA0//W.AAAAHSAAANz/1gAAAB4gAABE/9kAAABaAAAA3P/ZAAAAfQEAANz/2gAAAFoAAADc/9oAAAB9AQAA3P/bAAAAWgAAANz/2wAAAH0BAADc/9wAAABaAAAA3P/cAAAAfQEAANz/3QAAAC0AAAAN/90AAAAuAAAAYf7d.AAAAOgAAAPD+3QAAAEEAAABh/90AAABDAAAAkP/dAAAATwAAAJD/3QAAAGEAAADm/t0AAABlAAAA8P7dAAAAaQAAALf/3QAAAG8AAADw/t0AAAB1AAAAFf/dAAAAqwAAAB//3QAAALsAAABr/90AAADAAAAAYf/d.AAAAwQAAAGH/3QAAAMIAAABh/90AAADDAAAAYf/dAAAAxAAAAGH/3QAAAMcAAACQ/90AAADSAAAAkP/dAAAA0wAAAJD/3QAAANQAAACQ/90AAADVAAAAkP/dAAAA1gAAAJD/3QAAAOAAAADm/t0AAADhAAAA5v7d.AAAA4gAAAOb+3QAAAOMAAADm/t0AAADkAAAA5v7dAAAA5QAAAOb+3QAAAOgAAADw/t0AAADpAAAA8P7dAAAA6gAAAPD+3QAAAOsAAADw/t0AAADyAAAA8P7dAAAA8wAAAPD+3QAAAPQAAADw/t0AAAD1AAAA8P7d.AAAA9gAAAPD+3QAAAPkAAAAV/90AAAD6AAAAFf/dAAAA+wAAABX/3QAAAPwAAAAV/90AAAAGAQAAkP/dAAAADAEAAJD/3QAAABsBAADw/t0AAABvAQAAFf/dAAAAHCAAAJD/3QAAAB0gAADc/90AAAAeIAAA+P7e.AAAALgAAAGv/3gAAADoAAAC3/94AAAAcIAAA3P/eAAAAHiAAAET/3wAAAC0AAAAmAN8AAAAcIAAAkP/fAAAAHSAAAJD/3wAAAB4gAACt/+gAAAB4AAAA3P/pAAAAeAAAANz/6gAAAHgAAADc/+sAAAB4AAAA3P/w.AAAAHCAAAKT/8AAAAB0gAACQ//AAAAAeIAAAt//xAAAAHCAAAGv/8QAAAB0gAACQ//EAAAAeIAAApP/yAAAALQAAACYA8gAAAC4AAADc//IAAAB4AAAAwf/yAAAAHCAAAGv/8gAAAB0gAAC3//IAAAAeIAAAff/z.AAAALQAAACYA8wAAAC4AAADc//MAAAB4AAAAwf/zAAAAHCAAAGv/8wAAAB0gAAC3//MAAAAeIAAAff/0AAAALQAAACYA9AAAAC4AAADc//QAAAB4AAAAwf/0AAAAHCAAAGv/9AAAAB0gAAC3//QAAAAeIAAAff/1.AAAALQAAACYA9QAAAC4AAADc//UAAAB4AAAAwf/1AAAAHCAAAGv/9QAAAB0gAAC3//UAAAAeIAAAff/2AAAALQAAACYA9gAAAC4AAADc//YAAAB4AAAAwf/2AAAAHCAAAGv/9gAAAB0gAAC3//YAAAAeIAAAff/9.AAAALQAAANz//QAAAC4AAADc/v0AAAA6AAAAa//9AAAAqwAAANz//QAAALsAAADc//0AAAAeIAAA0/7/AAAALQAAANz//wAAAC4AAADc/v8AAAA6AAAAa///AAAAqwAAANz//wAAALsAAADc//8AAAAeIAAA0/4A.AQAALQAAANP/AAEAAC4AAADc/wABAAA6AAAA3P8AAQAAQQAAADkAAAEAAEMAAADc/wABAABHAAAA3P8AAQAATwAAANz/AAEAAFEAAADc/wABAABUAAAAYf8AAQAAVgAAAH3/AAEAAFcAAACQ/wABAABZAAAAYf8A.AQAAYwAAANz/AAEAAGQAAADc/wABAABlAAAA3P8AAQAAZgAAALf/AAEAAG8AAADc/wABAABxAAAA3P8AAQAAdAAAANz/AAEAAHYAAACI/wABAAB3AAAArf8AAQAAeQAAAHX/AAEAAKsAAAC3/wABAADAAAAAOQAA.AQAAwQAAADkAAAEAAMIAAAA5AAABAADDAAAAOQAAAQAAxAAAADkAAAEAANIAAADc/wABAADTAAAA3P8AAQAA1AAAANz/AAEAANUAAADc/wABAADWAAAA3P8AAQAA3QAAAGH/AAEAAOcAAADc/wABAADoAAAA3P8A.AQAA6QAAANz/AAEAAOoAAADc/wABAADrAAAA3P8AAQAA8gAAANz/AAEAAPMAAADc/wABAAD0AAAA3P8AAQAA9QAAANz/AAEAAPYAAADc/wABAAD9AAAAdf8AAQAA/wAAAHX/AAEAAAABAAA5AAABAAACAQAAOQAA.AQAABAEAADkAAAEAAAYBAADc/wABAAAIAQAA3P8AAQAACgEAANz/AAEAAAsBAADc/wABAAAMAQAA3P8AAQAADwEAANz/AAEAABEBAADc/wABAAATAQAA3P8AAQAAFQEAANz/AAEAABcBAADc/wABAAAZAQAA3P8A.AQAAGwEAANz/AAEAABwBAADc/wABAAAgAQAA3P8AAQAATAEAANz/AAEAAE0BAADc/wABAABOAQAA3P8AAQAATwEAANz/AAEAAFABAADc/wABAABRAQAA3P8AAQAAYgEAAGH/AAEAAGMBAADc/wABAABkAQAAYf8A.AQAAZQEAANz/AAEAAHQBAACQ/wABAAB1AQAArf8AAQAAdgEAAGH/AAEAAHcBAAB1/wABAAB4AQAAYf8AAQAAHCAAAPj+AAEAAB0gAAAC/wABAAAeIAAALwACAQAALQAAANP/AgEAAC4AAADc/wIBAAA6AAAA3P8C.AQAAQQAAADkAAgEAAEMAAADc/wIBAABHAAAA3P8CAQAATwAAANz/AgEAAFEAAADc/wIBAABUAAAAYf8CAQAAVgAAAH3/AgEAAFcAAACQ/wIBAABZAAAAYf8CAQAAYwAAANz/AgEAAGQAAADc/wIBAABlAAAA3P8C.AQAAZgAAALf/AgEAAG8AAADc/wIBAABxAAAA3P8CAQAAdAAAANz/AgEAAHYAAACI/wIBAAB3AAAArf8CAQAAeQAAAHX/AgEAAKsAAAC3/wIBAADAAAAAOQACAQAAwQAAADkAAgEAAMIAAAA5AAIBAADDAAAAOQAC.AQAAxAAAADkAAgEAANIAAADc/wIBAADTAAAA3P8CAQAA1AAAANz/AgEAANUAAADc/wIBAADWAAAA3P8CAQAA3QAAAGH/AgEAAOcAAADc/wIBAADoAAAA3P8CAQAA6QAAANz/AgEAAOoAAADc/wIBAADrAAAA3P8C.AQAA8gAAANz/AgEAAPMAAADc/wIBAAD0AAAA3P8CAQAA9QAAANz/AgEAAPYAAADc/wIBAAD9AAAAdf8CAQAA/wAAAHX/AgEAAAABAAA5AAIBAAACAQAAOQACAQAABAEAADkAAgEAAAYBAADc/wIBAAAIAQAA3P8C.AQAACgEAANz/AgEAAAsBAADc/wIBAAAMAQAA3P8CAQAADwEAANz/AgEAABEBAADc/wIBAAATAQAA3P8CAQAAFQEAANz/AgEAABcBAADc/wIBAAAZAQAA3P8CAQAAGwEAANz/AgEAABwBAADc/wIBAAAgAQAA3P8C.AQAATAEAANz/AgEAAE0BAADc/wIBAABOAQAA3P8CAQAATwEAANz/AgEAAFABAADc/wIBAABRAQAA3P8CAQAAYgEAAGH/AgEAAGMBAADc/wIBAABkAQAAYf8CAQAAZQEAANz/AgEAAHQBAACQ/wIBAAB1AQAArf8C.AQAAdgEAAGH/AgEAAHcBAAB1/wIBAAB4AQAAYf8CAQAAHCAAAPj+AgEAAB0gAAAC/wIBAAAeIAAALwAEAQAALQAAANP/BAEAAC4AAADc/wQBAAA6AAAA3P8EAQAAQQAAADkABAEAAEMAAADc/wQBAABHAAAA3P8E.AQAATwAAANz/BAEAAFEAAADc/wQBAABUAAAAYf8EAQAAVgAAAH3/BAEAAFcAAACQ/wQBAABZAAAAYf8EAQAAYwAAANz/BAEAAGQAAADc/wQBAABlAAAA3P8EAQAAZgAAALf/BAEAAG8AAADc/wQBAABxAAAA3P8E.AQAAdAAAANz/BAEAAHYAAACI/wQBAAB3AAAArf8EAQAAqwAAALf/BAEAAMAAAAA5AAQBAADBAAAAOQAEAQAAwgAAADkABAEAAMMAAAA5AAQBAADEAAAAOQAEAQAA0gAAANz/BAEAANMAAADc/wQBAADUAAAA3P8E.AQAA1QAAANz/BAEAANYAAADc/wQBAADdAAAAYf8EAQAA5wAAANz/BAEAAOgAAADc/wQBAADpAAAA3P8EAQAA6gAAANz/BAEAAOsAAADc/wQBAADyAAAA3P8EAQAA8wAAANz/BAEAAPQAAADc/wQBAAD1AAAA3P8E.AQAA9gAAANz/BAEAAAABAAA5AAQBAAACAQAAOQAEAQAABAEAADkABAEAAAYBAADc/wQBAAAIAQAA3P8EAQAACgEAANz/BAEAAAsBAADc/wQBAAAMAQAA3P8EAQAADwEAANz/BAEAABEBAADc/wQBAAATAQAA3P8E.AQAAFQEAANz/BAEAABcBAADc/wQBAAAZAQAA3P8EAQAAGwEAANz/BAEAABwBAADc/wQBAAAgAQAA3P8EAQAATAEAANz/BAEAAE0BAADc/wQBAABOAQAA3P8EAQAATwEAANz/BAEAAFEBAADc/wQBAABiAQAAYf8E.AQAAYwEAANz/BAEAAGQBAABh/wQBAABlAQAA3P8EAQAAdAEAAJD/BAEAAHUBAACt/wQBAAB2AQAAYf8EAQAAeAEAAGH/BAEAABwgAAD4/gQBAAAdIAAAAv8EAQAAHiAAAC8ABgEAAFkAAADc/wYBAACrAAAA3P8G.AQAAuwAAANz/BgEAAN0AAADc/wYBAAB4AQAA3P8GAQAAHSAAACYADAEAAFkAAADc/wwBAACrAAAA3P8MAQAAuwAAANz/DAEAAN0AAADc/wwBAAB4AQAA3P8MAQAAHSAAACYADgEAAEEAAADc/w4BAABWAAAA3P8O.AQAAWQAAAJD/DgEAAKsAAADc/w4BAAC7AAAA3P8OAQAAwAAAANz/DgEAAMEAAADc/w4BAADCAAAA3P8OAQAAwwAAANz/DgEAAMQAAADc/w4BAADdAAAAkP8OAQAAAAEAANz/DgEAAAIBAADc/w4BAAAEAQAA3P8O.AQAAdgEAAJD/DgEAAHgBAACQ/w4BAAAcIAAA0/8OAQAAHSAAAMn/DgEAAB4gAABE/xABAABBAAAA3P8QAQAAVgAAANz/EAEAAFkAAACQ/xABAACrAAAA3P8QAQAAuwAAANz/EAEAAMAAAADc/xABAADBAAAA3P8Q.AQAAwgAAANz/EAEAAMMAAADc/xABAADEAAAA3P8QAQAA3QAAAJD/EAEAAHgBAACQ/xABAAAcIAAA0/8QAQAAHSAAAMn/EAEAAB4gAABE/xsBAAB4AAAA3P8eAQAAVAAAALf/HgEAAFkAAACa/x4BAACrAAAA3P8e.AQAAuwAAANz/HgEAAN0AAACa/x4BAABkAQAAt/8eAQAAeAEAAJr/HgEAABwgAADT/x4BAAAdIAAA0/8eAQAAHiAAAMn/OQEAAC0AAADc/zkBAABBAAAALwA5AQAATwAAALf/OQEAAFQAAADm/jkBAABVAAAAmv85.AQAAVgAAAB//OQEAAFcAAABE/zkBAABZAAAA8P45AQAAZQAAANz/OQEAAG8AAADc/zkBAAB1AAAA3P85AQAAeQAAAET/OQEAAMAAAAAvADkBAADBAAAALwA5AQAAwgAAAC8AOQEAAMMAAAAvADkBAADEAAAALwA5.AQAA0gAAALf/OQEAANMAAAC3/zkBAADUAAAAt/85AQAA1QAAALf/OQEAANYAAAC3/zkBAADZAAAAmv85AQAA2gAAAJr/OQEAANsAAACa/zkBAADcAAAAmv85AQAA3QAAAPD+OQEAAOgAAADc/zkBAADpAAAA3P85.AQAA6gAAANz/OQEAAOsAAADc/zkBAADyAAAA3P85AQAA8wAAANz/OQEAAPQAAADc/zkBAAD1AAAA3P85AQAA9gAAANz/OQEAAPkAAADc/zkBAAD6AAAA3P85AQAA+wAAANz/OQEAAPwAAADc/zkBAAD9AAAARP85.AQAA/wAAAET/OQEAABsBAADc/zkBAABkAQAA5v45AQAAbgEAAJr/OQEAAG8BAADc/zkBAAB4AQAA8P45AQAAHCAAAGH+OQEAAB0gAADm/T0BAAAtAAAA3P89AQAAQQAAAC8APQEAAE8AAAC3/z0BAABUAAAA5v49.AQAAVQAAAJr/PQEAAFYAAAAf/z0BAABXAAAARP89AQAAWQAAAPD+PQEAAGUAAADc/z0BAABvAAAA3P89AQAAdQAAANz/PQEAAHkAAABE/z0BAADAAAAALwA9AQAAwQAAAC8APQEAAMIAAAAvAD0BAADDAAAALwA9.AQAAxAAAAC8APQEAANIAAAC3/z0BAADTAAAAt/89AQAA1AAAALf/PQEAANUAAAC3/z0BAADWAAAAt/89AQAA2QAAAJr/PQEAANoAAACa/z0BAADbAAAAmv89AQAA3AAAAJr/PQEAAN0AAADw/j0BAADoAAAA3P89.AQAA6QAAANz/PQEAAOoAAADc/z0BAADrAAAA3P89AQAA8gAAANz/PQEAAPMAAADc/z0BAAD0AAAA3P89AQAA9QAAANz/PQEAAPYAAADc/z0BAAD5AAAA3P89AQAA+gAAANz/PQEAAPsAAADc/z0BAAD8AAAA3P89.AQAA/QAAAET/PQEAAP8AAABE/z0BAAAbAQAA3P89AQAAZAEAAOb+PQEAAG4BAACa/z0BAABvAQAA3P89AQAAeAEAAPD+PQEAABwgAABh/j0BAAAdIAAA5v1AAQAAbAAAAD//SAEAABwgAABr/0gBAAAdIAAAkP9I.AQAAHiAAAKT/VAEAAC0AAACt/1QBAAAuAAAAt/9UAQAAOgAAAMH/VAEAAEEAAACt/1QBAABDAAAAmv9UAQAAVAAAAGv/VAEAAFYAAACQ/1QBAABXAAAArf9UAQAAWQAAAH3/VAEAAGEAAADT/1QBAABlAAAApP9U.AQAAbwAAAKT/VAEAAHUAAACk/1QBAAB5AAAAkP9UAQAAqwAAAJD/VAEAALsAAADc/1QBAADAAAAArf9UAQAAwQAAAK3/VAEAAMIAAACt/1QBAADDAAAArf9UAQAAxAAAAK3/VAEAAMcAAACa/1QBAADdAAAAff9U.AQAA4AAAANP/VAEAAOEAAADT/1QBAADiAAAA0/9UAQAA4wAAANP/VAEAAOQAAADT/1QBAADlAAAA0/9UAQAA6AAAAKT/VAEAAOkAAACk/1QBAADqAAAApP9UAQAA6wAAAKT/VAEAAPIAAACk/1QBAADzAAAApP9U.AQAA9AAAAKT/VAEAAPUAAACk/1QBAAD2AAAApP9UAQAA+QAAAKT/VAEAAPoAAACk/1QBAAD7AAAApP9UAQAA/AAAAKT/VAEAAP0AAACQ/1QBAAD/AAAAkP9UAQAABgEAAJr/VAEAAAwBAACa/1QBAAAbAQAApP9U.AQAAZAEAAGv/VAEAAG8BAACk/1QBAAB4AQAAff9UAQAAHCAAAGv/VAEAAB0gAAB9/1QBAAAeIAAA3P9VAQAALQAAAH3/VQEAAC4AAABE/1UBAAA6AAAA3P9VAQAAYwAAANP/VQEAAGQAAADc/1UBAABlAAAA0/9V.AQAAZwAAANz/VQEAAGgAAADc/1UBAABtAAAA3P9VAQAAbgAAANz/VQEAAG8AAADT/1UBAABxAAAA3P9VAQAAcgAAANz/VQEAAHgAAADJ/1UBAACrAAAAt/9VAQAA5wAAANP/VQEAAOgAAADT/1UBAADpAAAA0/9V.AQAA6gAAANP/VQEAAOsAAADT/1UBAADxAAAA3P9VAQAA8gAAANP/VQEAAPMAAADT/1UBAAD0AAAA0/9VAQAA9QAAANP/VQEAAPYAAADT/1UBAAAHAQAA0/9VAQAADQEAANP/VQEAAA8BAABIAFUBAAAbAQAA0/9V.AQAAHwEAANz/VQEAAEgBAADc/1UBAABVAQAA3P9VAQAAWQEAANz/VQEAAB0gAABWAFUBAAAeIAAAyf5YAQAALQAAAK3/WAEAAC4AAAC3/1gBAAA6AAAAwf9YAQAAQQAAAK3/WAEAAEMAAACa/1gBAABUAAAAa/9Y.AQAAVgAAAJD/WAEAAFcAAACt/1gBAABZAAAAff9YAQAAYQAAANP/WAEAAGUAAACk/1gBAABvAAAApP9YAQAAdQAAAKT/WAEAAHkAAACQ/1gBAACrAAAAkP9YAQAAuwAAANz/WAEAAMAAAACt/1gBAADBAAAArf9Y.AQAAwgAAAK3/WAEAAMMAAACt/1gBAADEAAAArf9YAQAAxwAAAJr/WAEAAN0AAAB9/1gBAADgAAAA0/9YAQAA4QAAANP/WAEAAOIAAADT/1gBAADjAAAA0/9YAQAA5AAAANP/WAEAAOUAAADT/1gBAADoAAAApP9Y.AQAA6QAAAKT/WAEAAOoAAACk/1gBAADrAAAApP9YAQAA8gAAAKT/WAEAAPMAAACk/1gBAAD0AAAApP9YAQAA9QAAAKT/WAEAAPYAAACk/1gBAAD5AAAApP9YAQAA+gAAAKT/WAEAAPsAAACk/1gBAAD8AAAApP9Y.AQAA/QAAAJD/WAEAAP8AAACQ/1gBAAAGAQAAmv9YAQAADAEAAJr/WAEAABsBAACk/1gBAABkAQAAa/9YAQAAbwEAAKT/WAEAAHgBAAB9/1gBAAAcIAAAa/9YAQAAHSAAAH3/WAEAAB4gAADc/1kBAAAtAAAAff9Z.AQAALgAAAET/WQEAADoAAADc/1kBAABjAAAA0/9ZAQAAZAAAANz/WQEAAGUAAADT/1kBAABnAAAA3P9ZAQAAaAAAANz/WQEAAG0AAADc/1kBAABuAAAA3P9ZAQAAbwAAANP/WQEAAHEAAADc/1kBAAByAAAA3P9Z.AQAAeAAAAMn/WQEAAKsAAAC3/1kBAADnAAAA0/9ZAQAA6AAAANP/WQEAAOkAAADT/1kBAADqAAAA0/9ZAQAA6wAAANP/WQEAAPEAAADc/1kBAADyAAAA0/9ZAQAA8wAAANP/WQEAAPQAAADT/1kBAAD1AAAA0/9Z.AQAA9gAAANP/WQEAAAcBAADT/1kBAAANAQAA0/9ZAQAADwEAANz/WQEAABsBAADT/1kBAAAfAQAA3P9ZAQAASAEAANz/WQEAAFUBAADc/1kBAABZAQAA3P9ZAQAAHSAAAFYAWQEAAB4gAADJ/l4BAABBAAAAJgBe.AQAAwAAAACYAXgEAAMEAAAAmAF4BAADCAAAAJgBeAQAAwwAAACYAXgEAAMQAAAAmAGABAABBAAAAJgBgAQAAwAAAACYAYAEAAMEAAAAmAGABAADCAAAAJgBgAQAAwwAAACYAYAEAAMQAAAAmAGQBAAAtAAAARP9k.AQAALgAAAA3/ZAEAADoAAAAf/2QBAABBAAAAYf9kAQAAQwAAAIj/ZAEAAFQAAADc/2QBAABhAAAArf5kAQAAYwAAAKT+ZAEAAGUAAACk/mQBAABpAAAAwf9kAQAAbwAAAKT+ZAEAAHIAAADT/mQBAABzAAAArf5k.AQAAdQAAAMn+ZAEAAHcAAACt/mQBAAB5AAAAwf5kAQAAqwAAAET/ZAEAALsAAACQ/2QBAADAAAAAYf9kAQAAwQAAAGH/ZAEAAMIAAABh/2QBAADDAAAAYf9kAQAAxAAAAGH/ZAEAAMcAAACI/2QBAADgAAAArf5k.AQAA4QAAAK3+ZAEAAOIAAACt/mQBAADjAAAArf5kAQAA5AAAAK3+ZAEAAOUAAACt/mQBAADnAAAApP5kAQAA6AAAAKT+ZAEAAOkAAACk/mQBAADqAAAApP5kAQAA6wAAAKT+ZAEAAPIAAACk/mQBAADzAAAApP5k.AQAA9AAAAKT+ZAEAAPUAAACk/mQBAAD2AAAApP5kAQAA+QAAAMn+ZAEAAPoAAADJ/mQBAAD7AAAAyf5kAQAA/AAAAMn+ZAEAAP0AAADB/mQBAAD/AAAAwf5kAQAABgEAAIj/ZAEAAAcBAACk/mQBAAAMAQAAiP9k.AQAADQEAAKT+ZAEAABsBAACk/mQBAABVAQAA0/5kAQAAWQEAANP+ZAEAAF8BAACt/mQBAABhAQAArf5kAQAAZAEAANz/ZAEAAG8BAADJ/mQBAAAdIAAA0/9kAQAAHiAAAPj+bgEAAFoAAADc/24BAAB9AQAA3P94.AQAALQAAAA3/eAEAAC4AAABh/ngBAAA6AAAA8P54AQAAQQAAAGH/eAEAAEMAAACQ/3gBAABPAAAAkP94AQAAYQAAAOb+eAEAAGUAAADw/ngBAABpAAAAt/94AQAAbwAAAPD+eAEAAHUAAAAV/3gBAACrAAAAH/94.AQAAuwAAAGv/eAEAAMAAAABh/3gBAADBAAAAYf94AQAAwgAAAGH/eAEAAMMAAABh/3gBAADEAAAAYf94AQAAxwAAAJD/eAEAANIAAACQ/3gBAADTAAAAkP94AQAA1AAAAJD/eAEAANUAAACQ/3gBAADWAAAAkP94.AQAA4AAAAOb+eAEAAOEAAADm/ngBAADiAAAA5v54AQAA4wAAAOb+eAEAAOQAAADm/ngBAADlAAAA5v54AQAA6AAAAPD+eAEAAOkAAADw/ngBAADqAAAA8P54AQAA6wAAAPD+eAEAAPIAAADw/ngBAADzAAAA8P54.AQAA9AAAAPD+eAEAAPUAAADw/ngBAAD2AAAA8P54AQAA+QAAABX/eAEAAPoAAAAV/3gBAAD7AAAAFf94AQAA/AAAABX/eAEAAAYBAACQ/3gBAAAMAQAAkP94AQAAGwEAAPD+eAEAAG8BAAAV/3gBAAAcIAAAkP94.AQAAHSAAANz/eAEAAB4gAAD4/n0BAAAtAAAA3P99AQAAHCAAANz/fQEAAB0gAADc/30BAAAeIAAA3P8cIAAAQQAAAPj+HCAAAEIAAADB/xwgAABDAAAAt/8cIAAARAAAAMH/HCAAAEYAAADB/xwgAABHAAAAt/8c.IAAASAAAAMH/HCAAAEoAAADB/xwgAABLAAAAwf8cIAAATAAAAMH/HCAAAE8AAAC3/xwgAABQAAAAwf8cIAAAUQAAALf/HCAAAFIAAADB/xwgAABYAAAAiP8cIAAAWgAAANz/HCAAAGYAAAC3/xwgAABuAAAAkP8c.IAAAbwAAAGv/HCAAAHIAAACQ/xwgAAB2AAAAt/8cIAAAdwAAALf/HCAAAHkAAAC3/xwgAADAAAAA+P4cIAAAwQAAAPj+HCAAAMIAAAD4/hwgAADDAAAA+P4cIAAAxAAAAPj+HCAAAMYAAAB9/hwgAADHAAAAt/8c.IAAA0gAAALf/HCAAANMAAAC3/xwgAADUAAAAt/8cIAAA1QAAALf/HCAAANYAAAC3/xwgAADeAAAAwf8cIAAA3wAAAMH/HCAAAPAAAAC3/xwgAADxAAAAkP8cIAAA8gAAAGv/HCAAAPMAAABr/xwgAAD0AAAAa/8c.IAAA9QAAAGv/HCAAAPYAAABr/xwgAAD9AAAAt/8cIAAA/wAAALf/HCAAAAYBAAC3/xwgAAAMAQAAt/8cIAAADgEAAMH/HCAAAB4BAAC3/xwgAAA5AQAAwf8cIAAAPQEAAMH/HCAAAEgBAACQ/xwgAABUAQAAwf8c.IAAAVQEAAJD/HCAAAFgBAADB/xwgAABZAQAAkP8cIAAAfQEAANz/HiAAAEEAAAAmAB4gAABCAAAAt/8eIAAAQwAAAJD/HiAAAEQAAAC3/x4gAABGAAAAt/8eIAAARwAAALf/HiAAAEgAAAC3/x4gAABKAAAALwAe.IAAASwAAALf/HiAAAEwAAAC3/x4gAABPAAAAkP8eIAAAUAAAALf/HiAAAFEAAACQ/x4gAABSAAAAt/8eIAAAVAAAAOb+HiAAAFYAAACI/h4gAABXAAAAA/8eIAAAWAAAALf/HiAAAFkAAACI/h4gAABmAAAA3P8e.IAAAbgAAALf/HiAAAG8AAAC3/x4gAAByAAAAt/8eIAAAdgAAABX/HiAAAHcAAAA8/x4gAAB5AAAAkP8eIAAAwAAAACYAHiAAAMEAAAAmAB4gAADCAAAAJgAeIAAAwwAAACYAHiAAAMQAAAAmAB4gAADGAAAAJgAe.IAAAxwAAAJD/HiAAANIAAACQ/x4gAADTAAAAkP8eIAAA1AAAAJD/HiAAANUAAACQ/x4gAADWAAAAkP8eIAAA3QAAAIj+HiAAAN4AAAC3/x4gAADfAAAAt/8eIAAA8AAAALf/HiAAAPEAAAC3/x4gAADyAAAAt/8e.IAAA8wAAALf/HiAAAPQAAAC3/x4gAAD1AAAAt/8eIAAA9gAAALf/HiAAAP0AAACQ/x4gAAD/AAAAkP8eIAAABgEAAJD/HiAAAAwBAACQ/x4gAAAOAQAAt/8eIAAAHgEAALf/HiAAADkBAAC3/x4gAAA9AQAAt/8e.IAAASAEAALf/HiAAAFQBAAC3/x4gAABVAQAAt/8eIAAAWAEAALf/HiAAAFkBAAC3/x4gAABkAQAA5v4eIAAAeAEAAIj+`.split(`.`).join(``),Zp=1e-6,Qp=5e4;function $p(e){if(e.length<2)return[];let t=(e,t)=>[(e[0]+t[0])/2,(e[1]+t[1])/2],n=[],r=e.length,i=e.findIndex(([,,e])=>e),a=i<0;a&&(i=0);for(let o=0;o<r;o+=1){let s=e[(i+o)%r],c=e[(i+o+1)%r];if(o===0&&a){n.push({at:t(s,c)});continue}if(s[2]){n.push({at:[s[0],s[1]]});continue}n[n.length-1].control=[s[0],s[1]],c[2]||n.push({at:t(s,c)})}return a&&(n[n.length-1].control=[e[0][0],e[0][1]]),n.map((e,t)=>{let r=n[(t+1)%n.length].at;return e.control?{a:e.at,c:e.control,b:r}:{a:e.at,b:r}})}function em(e){if(e.length<2)return e;let t=e.map(e=>e.map(mm)),n=t.map(e=>e.map(()=>[])),r={steps:Qp},i=!1;for(let e=0;e<t.length;e+=1)for(let a=e+1;a<t.length;a+=1)Dm(Em(t[e]),Em(t[a]))&&t[e].forEach((o,s)=>t[a].forEach((t,c)=>{for(let[l,u]of am(o,t,r)){i=!0;let r=bm(o,l),d=bm(t,u),f=r??d??ym(dm(o,l),dm(t,u));r||n[e][s].push({t:l,point:f}),d||n[a][c].push({t:u,point:f})}}));if(!i||r.steps<0)return e;let a=[];t.forEach((e,t)=>e.forEach((e,r)=>{let i=e.a,o=0;for(let s of n[t][r].sort((e,t)=>e.t-t.t))s.t<=o||_m(s.point,i)||_m(s.point,e.b)||(a.push(pm(e,o,s.t,i,s.point)),i=s.point,o=s.t);a.push(pm(e,o,1,i,e.b))}));let o=t.flat(),s=[],c=new Set;for(let e of a){let[t,n]=dm(e,.5),r=e.b[0]-e.a[0],i=e.b[1]-e.a[1],a=Math.hypot(r,i);if(a<Zp)continue;let l=Math.min(.001,a*.001)/a,u=nm(o,t-i*l,n+r*l)!==0,d=nm(o,t+i*l,n-r*l)!==0;if(u===d)continue;let f=d?e:hm(e),p=`${gm(f.a)} ${f.c?gm(f.c):``} ${gm(f.b)}`;c.has(p)||(c.add(p),s.push(f))}return tm(s)??e}function tm(e){let t=new Map;for(let n of e){let e=gm(n.a);t.set(e,[...t.get(e)??[],n])}let n=new Set,r=[];for(let i of e){if(n.has(i))continue;let e=[],a=i;for(;a&&(n.add(a),e.push(a),gm(a.b)!==gm(i.a));){let e=wm(a);a=(t.get(gm(a.b))??[]).filter(e=>!n.has(e)).sort((t,n)=>xm(e,Cm(t))-xm(e,Cm(n)))[0]}if(!a)return;e.length>=2&&r.push(e)}return r}function nm(e,t,n){let r=0;for(let i of e){if(!i.c){r+=rm(i.a,i.b,t,n);continue}let e=i.a[1]-2*i.c[1]+i.b[1],a=e===0?-1:(i.a[1]-i.c[1])/e;r+=a>0&&a<1?im(i,0,a,t,n)+im(i,a,1,t,n):im(i,0,1,t,n)}return r}function rm(e,t,n,r){return e[1]>r==t[1]>r?0:e[0]+(r-e[1])*(t[0]-e[0])/(t[1]-e[1])>n?t[1]>e[1]?1:-1:0}function im(e,t,n,r,i){let a=dm(e,t)[1],o=dm(e,n)[1];if(a>i==o>i)return 0;let s=t,c=n;for(let t=0;t<52;t+=1){let t=(s+c)/2;dm(e,t)[1]>i==a>i?s=t:c=t}return dm(e,(s+c)/2)[0]>r?o>a?1:-1:0}function am(e,t,n){return Dm(Tm(e),Tm(t))?!e.c&&!t.c?om(e,t):e.c?t.c?cm(e,t,n):sm(t,e).map(([e,t])=>[t,e]):sm(e,t):[]}function om(e,t){let n=e.b[0]-e.a[0],r=e.b[1]-e.a[1],i=t.b[0]-t.a[0],a=t.b[1]-t.a[1],o=Math.hypot(n,r),s=Math.hypot(i,a);if(o<Zp||s<Zp)return[];let c=t.a[0]-e.a[0],l=t.a[1]-e.a[1],u=n*a-r*i;if(Math.abs(u)<=1e-12*o*s){if(Math.abs(c*r-l*n)/o>Zp)return[];let u=(e,t,n,r,i)=>((e[0]-t[0])*n+(e[1]-t[1])*r)/(i*i),d=[];for(let[i,a]of[[t.a,0],[t.b,1]]){let t=u(i,e.a,n,r,o);t>=-1e-6/o&&t<=1+Zp/o&&d.push([vm(t),a])}for(let[n,r]of[[e.a,0],[e.b,1]]){let e=u(n,t.a,i,a,s);e>=-1e-6/s&&e<=1+Zp/s&&d.push([r,vm(e)])}return d}let d=(c*a-l*i)/u,f=(c*r-l*n)/u;return d>=-1e-6/o&&d<=1+Zp/o&&f>=-1e-6/s&&f<=1+Zp/s?[[vm(d),vm(f)]]:[]}function sm(e,t){let n=e.b[0]-e.a[0],r=e.b[1]-e.a[1],i=Math.hypot(n,r);if(i<Zp)return[];let a=t=>((t[0]-e.a[0])*r-(t[1]-e.a[1])*n)/i,o=a(t.a),s=a(t.c),c=a(t.b),l=[];for(let a of um(o-2*s+c,2*(s-o),o)){if(a<-1e-9||a>1.000000001)continue;let o=dm(t,vm(a)),s=((o[0]-e.a[0])*n+(o[1]-e.a[1])*r)/(i*i);s>=-1e-6/i&&s<=1+Zp/i&&l.push([vm(s),vm(a)])}return l}function cm(e,t,n){let r=[],i=(a,o,s,c,l)=>{if(--n.steps<0)return;let u=Tm(pm(e,a,o,dm(e,a),dm(e,o))),d=Tm(pm(t,s,c,dm(t,s),dm(t,c)));if(!Dm(u,d))return;if(l>=40||Math.max(u[2]-u[0],u[3]-u[1],d[2]-d[0],d[3]-d[1])<.001){let n=lm(e,t,(a+o)/2,(s+c)/2);n&&!r.some(([r,i])=>_m(dm(e,r),dm(e,n[0]))&&_m(dm(t,i),dm(t,n[1])))&&r.push(n);return}let f=(a+o)/2,p=(s+c)/2;i(a,f,s,p,l+1),i(a,f,p,c,l+1),i(f,o,s,p,l+1),i(f,o,p,c,l+1)};return i(0,1,0,1,0),r}function lm(e,t,n,r){for(let i=0;i<30;i+=1){let[i,a]=dm(e,n),[o,s]=dm(t,r),c=i-o,l=a-s;if(Math.hypot(c,l)<1e-9)break;let[u,d]=fm(e,n),[f,p]=fm(t,r),m=f*d-u*p;if(Math.abs(m)<1e-18)break;n=vm(n+(c*p-f*l)/m),r=vm(r+(d*c-u*l)/m)}return Math.hypot(dm(e,n)[0]-dm(t,r)[0],dm(e,n)[1]-dm(t,r)[1])<1e-4?[n,r]:void 0}function um(e,t,n){let r=Math.max(Math.abs(e),Math.abs(t),Math.abs(n));if(r===0)return[];if(Math.abs(e)<=1e-12*r)return Math.abs(t)<=1e-12*r?[]:[-n/t];let i=t*t-4*e*n;if(i<0)return i>-1e-12*t*t?[-t/(2*e)]:[];let a=-(t+(t<0?-1:1)*Math.sqrt(i))/2;return a===0?[0]:[a/e,n/a]}function dm(e,t){let{a:n,b:r,c:i}=e;if(!i)return[n[0]+(r[0]-n[0])*t,n[1]+(r[1]-n[1])*t];let a=1-t;return[a*a*n[0]+2*a*t*i[0]+t*t*r[0],a*a*n[1]+2*a*t*i[1]+t*t*r[1]]}function fm(e,t){let{a:n,b:r,c:i}=e;return i?[2*((1-t)*(i[0]-n[0])+t*(r[0]-i[0])),2*((1-t)*(i[1]-n[1])+t*(r[1]-i[1]))]:[r[0]-n[0],r[1]-n[1]]}function pm(e,t,n,r,i){let{a,b:o,c:s}=e;if(!s)return{a:r,b:i};let c=(1-t)*(1-n),l=(1-t)*n+t*(1-n),u=t*n;return{a:r,c:[c*a[0]+l*s[0]+u*o[0],c*a[1]+l*s[1]+u*o[1]],b:i}}function mm(e){let{a:t,b:n,c:r}=e;if(!r)return e;let i=n[0]-t[0],a=n[1]-t[1],o=Math.hypot(i,a);if(o<Zp)return e;let s=((r[0]-t[0])*i+(r[1]-t[1])*a)/(o*o);return Math.abs((r[0]-t[0])*a-(r[1]-t[1])*i)/o<Zp&&s>=0&&s<=1?{a:t,b:n}:e}var hm=e=>e.c?{a:e.b,c:e.c,b:e.a}:{a:e.b,b:e.a},gm=e=>`${e[0]},${e[1]}`,_m=(e,t)=>Math.hypot(e[0]-t[0],e[1]-t[1])<Zp,vm=e=>Math.min(1,Math.max(0,e)),ym=(e,t)=>[(e[0]+t[0])/2,(e[1]+t[1])/2],bm=(e,t)=>{let n=dm(e,t);return _m(n,e.a)?e.a:_m(n,e.b)?e.b:void 0},xm=(e,t)=>Math.atan2(e[0]*t[1]-e[1]*t[0],e[0]*t[0]+e[1]*t[1]),Sm=(e,t,n)=>_m(e,t)?[n.b[0]-n.a[0],n.b[1]-n.a[1]]:[t[0]-e[0],t[1]-e[1]],Cm=e=>Sm(e.a,e.c??e.b,e),wm=e=>Sm(e.c??e.a,e.b,e);function Tm(e){let t=[e.a[0],e.b[0],...e.c?[e.c[0]]:[]],n=[e.a[1],e.b[1],...e.c?[e.c[1]]:[]];return[Math.min(...t),Math.min(...n),Math.max(...t),Math.max(...n)]}function Em(e){return e.map(Tm).reduce((e,t)=>[Math.min(e[0],t[0]),Math.min(e[1],t[1]),Math.max(e[2],t[2]),Math.max(e[3],t[3])],[1/0,1/0,-1/0,-1/0])}var Dm=(e,t)=>e[0]<=t[2]+Zp&&t[0]<=e[2]+Zp&&e[1]<=t[3]+Zp&&t[1]<=e[3]+Zp,Om=[{key:`text`,label:`Text`,type:`string`,default:`Shumbark`,max:1e3},{...q(`size`,`Size`,100),min:.001},q(`kerning`,`Kerning`,0,!0),q(`leading`,`Leading`,0,!0),ql(`align`,`Align`,[[`left`,`Left`],[`center`,`Center`],[`right`,`Right`]],`center`)],km;function Am(){if(km)return km;let e=Uint8Array.from(atob(Xp),e=>e.charCodeAt(0)),t=new DataView(e.buffer),n=0,r=()=>{let e=t.getUint16(n,!0);return n+=2,e},i=()=>{let e=t.getInt16(n,!0);return n+=2,e},a=()=>{let e=t.getUint32(n,!0);return n+=4,e},o=new Map;for(let t=r();t>0;--t){let t=a(),s=r(),c=Array.from({length:r()},()=>Array.from({length:r()},()=>[i(),i(),e[n++]===1]));o.set(t,{advance:s,outlines:c.map($p)})}let s=new Map;for(let e=a();e>0;--e){let e=a(),t=a();s.set(e*1114112+t,i())}return km={glyphs:o,kerning:s},km}var jm=new WeakMap;function Mm(e){let t=jm.get(e);return t||(t=em(e.outlines),jm.set(e,t)),t}function Nm(e,t,n,r){if(e.length<2)return;let i=([e,i])=>[n+e*t,r+i*t];return{closed:!0,knots:e.map((t,n)=>{let r=e[(n+e.length-1)%e.length],a=i(t.a),o=e=>{if(!e)return[0,0,0];let[t,n]=i(e);return[(t-a[0])*2/3,(n-a[1])*2/3,0]};return Fu(`bezier_corner`,[a[0],a[1],0],o(r.c),o(t.c))})}}var Pm=new WeakMap;function Fm(e){let t=Pm.get(e);if(t)return t;let{glyphs:n,kerning:r}=Am(),i=Z(e,`size`)/qp,a=Z(e,`kerning`),o=(Jp-Yp)*i+Z(e,`leading`),s=eu(e,`text`).split(`
`),c=n.get(63),l=s.map(e=>{let t=Array.from(e,e=>e.codePointAt(0)),o=0;return{codes:t,pens:t.map((e,s)=>{let l=o,u=n.get(e)??c;return o+=u.advance*i+a+(r.get(e*1114112+(t[s+1]??-1))??0)*i,l}),width:Math.max(0,o-a)}}),u=Math.max(0,...l.map(e=>e.width)),d=eu(e,`align`),f=(s.length-1)*o/2-(Jp+Yp)/2*i,p=[];l.forEach((e,t)=>{let r=d===`left`?-u/2:d===`right`?u/2-e.width:-e.width/2;e.codes.forEach((a,s)=>{let l=n.get(a)??c;for(let n of Mm(l)){let a=Nm(n,i,r+e.pens[s],f-t*o);a&&p.push(a)}})});let m={splines:p};return Pm.set(e,m),m}var Im=[`rectangle`,`circle`,`ellipse`,`arc`,`donut`,`ngon`,`star`,`text`,`helix`],Lm=[Y(`renderable`,`Renderable`,!1),q(`thickness`,`Thickness`,1),J(`sides`,`Sides`,12,3,100),Kl(`angle`,`Angle`,0)],Rm=[J(`steps`,`Steps`,6,0,100),Y(`optimize`,`Optimize`,!0),Y(`adaptive`,`Adaptive`,!1)],zm=[...Lm,...Rm];[...zm];var Bm=e=>4/3*Math.tan(e/4),Vm=Math.PI/180,Hm=(e,t,n=0)=>[e*Math.cos(t),e*Math.sin(t),n],Um=(e,t)=>[-Math.sin(e)*t,Math.cos(e)*t,0];function Wm(e,t,n,r,i){let a=r-n,o=Math.max(1,Math.ceil(Math.abs(a)/(Math.PI/2)-1e-9)),s=a/o,c=Bm(s),l=[];for(let r=0;r<=(i?o-1:o);r+=1){let a=n+s*r,u=[e*Math.cos(a),t*Math.sin(a),0],d=[-e*Math.sin(a)*c,t*Math.cos(a)*c,0],f=!i&&r===0,p=!i&&r===o;l.push(Fu(f||p?`bezier_corner`:`bezier`,u,f?Tu:[-d[0],-d[1],0],p?Tu:d))}return l}function Gm(e,t){let n=e.length,r=[],i=t=>e[(t+n)%n],a=(e,t)=>Math.hypot(i(t)[0]-i(e)[0],i(t)[1]-i(e)[1]);for(let e=0;e<n;e+=1){let[n,o]=i(e),[s,c]=i(e-1),[l,u]=i(e+1),d=a(e-1,e),f=a(e,e+1);if(d<1e-12||f<1e-12)continue;let p=(n-s)/d,m=(o-c)/d,h=(l-n)/f,g=(u-o)/f,_=Math.acos(Math.max(-1,Math.min(1,p*h+m*g))),v=t[e]??0;if(v<=0||_<1e-6){r.push(Fu(`corner`,[n,o,0]));continue}let y=Math.min(v*Math.tan(_/2),d/2,f/2),b=y/Math.tan(_/2)*Bm(_);r.push(Fu(`bezier_corner`,[n-p*y,o-m*y,0],Tu,[p*b,m*b,0])),r.push(Fu(`bezier_corner`,[n+h*y,o+g*y,0],[-h*b,-g*b,0],Tu))}return{closed:!0,knots:Km(r)}}function Km(e){let t=[];for(let n of e){let e=t.at(-1);e&&Math.hypot(n.point[0]-e.point[0],n.point[1]-e.point[1],n.point[2]-e.point[2])<1e-9?t[t.length-1]=Fu(`bezier_corner`,e.point,e.in,n.out):t.push(n)}let n=t[0],r=t.at(-1);return t.length>1&&n&&r&&Math.hypot(n.point[0]-r.point[0],n.point[1]-r.point[1])<1e-9&&(t[0]=Fu(`bezier_corner`,n.point,r.in,n.out),t.pop()),t}function qm(e){return{closed:!0,knots:Wm(e,e,0,Math.PI*2,!0)}}function Jm(e){let t=Z(e,`width`)/2,n=Z(e,`length`)/2,r=Math.min(Z(e,`corner_radius`),t,n);return{splines:[Gm([[-t,-n],[t,-n],[t,n],[-t,n]],[r,r,r,r])]}}function Ym(e){let t=Z(e,`radius`),n=Z(e,`from`)*Vm,r=Z(e,`to`)*Vm;for(;r<=n;)r+=Math.PI*2;let i=Wm(t,t,n,r,!1),a={closed:!1,knots:i};return Q(e,`pie`)&&(a={closed:!0,knots:[...i,Fu(`corner`,[0,0,0])]}),{splines:[Q(e,`reverse`)?Xu(a):a]}}function Xm(e){let t=Math.max(3,Math.round(Z(e,`sides`))),n=eu(e,`fit`)===`circumscribed`?Z(e,`radius`)/Math.cos(Math.PI/t):Z(e,`radius`);if(Q(e,`circular`)){let e=Math.PI*2/t,r=Bm(e)*n;return{splines:[{closed:!0,knots:Array.from({length:t},(t,i)=>{let a=e*i;return Fu(`bezier`,Hm(n,a),Um(a,-r),Um(a,r))})}]}}let r=Array.from({length:t},(e,r)=>[n*Math.cos(Math.PI*2*r/t),n*Math.sin(Math.PI*2*r/t)]);return{splines:[Gm(r,r.map(()=>Z(e,`corner_radius`)))]}}function Zm(e){let t=Math.max(3,Math.round(Z(e,`points`))),n=Z(e,`radius1`),r=Z(e,`radius2`),i=Z(e,`distortion`)*Vm,a=[],o=[];for(let s=0;s<t;s+=1){let c=Math.PI*2*s/t;a.push([n*Math.cos(c),n*Math.sin(c)]),o.push(Z(e,`fillet1`));let l=c+Math.PI/t+i;a.push([r*Math.cos(l),r*Math.sin(l)]),o.push(Z(e,`fillet2`))}return{splines:[Gm(a,o)]}}function Qm(e){let t=Z(e,`radius1`),n=Z(e,`radius2`),r=Z(e,`height`),i=Math.max(0,Z(e,`turns`)),a=2**(-2*Z(e,`bias`)),o=eu(e,`direction`)===`cw`?-1:1,s=i*Math.PI*2,c=Math.max(1,Math.ceil(i*4-1e-9)),l=1/c,u=e=>{let i=t+(n-t)*e,c=o*s*e;return[i*Math.cos(c),i*Math.sin(c),r*e**a]},d=e=>{let i=t+(n-t)*e,c=o*s*e,u=o*s,d=a===1?r:e>0?r*a*e**(a-1):r*l**(a-1);return[(n-t)*Math.cos(c)-i*u*Math.sin(c),(n-t)*Math.sin(c)+i*u*Math.cos(c),d]},f=[];for(let e=0;e<=c;e+=1){let t=e*l,n=l/3,r=d(t),i=e===0,a=e===c;f.push(Fu(`bezier_corner`,u(t),a||!i?[-r[0]*n,-r[1]*n,-r[2]*n]:Tu,a?Tu:[r[0]*n,r[1]*n,r[2]*n]))}return{splines:[{closed:!1,knots:f}]}}var $m=e=>[...e,...zm],eh={rectangle:{label:`Rectangle`,prefix:`Rectangle`,build:Jm,params:$m([q(`length`,`Length`,50),q(`width`,`Width`,50),q(`corner_radius`,`Corner Radius`,0)])},circle:{label:`Circle`,prefix:`Circle`,build:e=>({splines:[qm(Z(e,`radius`))]}),params:$m([q(`radius`,`Radius`,25)])},ellipse:{label:`Ellipse`,prefix:`Ellipse`,params:$m([q(`length`,`Length`,50),q(`width`,`Width`,30)]),build:e=>({splines:[{closed:!0,knots:Wm(Z(e,`width`)/2,Z(e,`length`)/2,0,Math.PI*2,!0)}]})},arc:{label:`Arc`,prefix:`Arc`,build:Ym,params:$m([q(`radius`,`Radius`,25),Kl(`from`,`From`,0),Kl(`to`,`To`,90),Y(`pie`,`Pie Slice`,!1),Y(`reverse`,`Reverse`,!1)])},donut:{label:`Donut`,prefix:`Donut`,params:$m([q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,15)]),build:e=>({splines:[qm(Z(e,`radius1`)),qm(Z(e,`radius2`))]})},ngon:{label:`NGon`,prefix:`NGon`,build:Xm,params:$m([q(`radius`,`Radius`,25),ql(`fit`,`Fit`,[[`inscribed`,`Inscribed`],[`circumscribed`,`Circumscribed`]],`inscribed`),J(`sides`,`Sides`,6,3,100),q(`corner_radius`,`Corner Radius`,0),Y(`circular`,`Circular`,!1)])},star:{label:`Star`,prefix:`Star`,build:Zm,params:$m([q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,12),J(`points`,`Points`,6,3,100),Kl(`distortion`,`Distortion`,0),q(`fillet1`,`Fillet Radius 1`,0),q(`fillet2`,`Fillet Radius 2`,0)])},text:{label:`Text`,prefix:`Text`,build:Fm,params:$m(Om)},helix:{label:`Helix`,prefix:`Helix`,build:Qm,params:$m([q(`radius1`,`Radius 1`,25),q(`radius2`,`Radius 2`,25),q(`height`,`Height`,50,!0),X(`turns`,`Turns`,1,0,1e3),X(`bias`,`Bias`,0,-1,1),ql(`direction`,`Direction`,[[`cw`,`CW`],[`ccw`,`CCW`]],`ccw`)])}};function th(e){return typeof e==`string`&&Im.includes(e)}var nh=e=>({steps:Z(e,`steps`),optimize:Q(e,`optimize`),adaptive:Q(e,`adaptive`)}),rh=new WeakMap;function ih(e,t){let n=rh.get(t);if(n?.kind===e)return n.shape;let r=eh[e].build(t);return rh.set(t,{kind:e,shape:r}),r}var ah=[`gravity`,`wind`,`deflector`,`ripple`,`wave`],oh=e=>ah.includes(e),sh={gravity:`particles`,wind:`particles`,deflector:`particles`,ripple:`geometry`,wave:`geometry`},ch=q(`icon_size`,`Icon Size`,10),lh={gravity:{label:`Gravity`,prefix:`Gravity`,params:[X(`strength`,`Strength`,1,-1e4,1e4),ch]},wind:{label:`Wind`,prefix:`Wind`,params:[X(`strength`,`Strength`,1,-1e4,1e4),X(`turbulence`,`Turbulence`,0,0,1e4),ch]},deflector:{label:`Deflector`,prefix:`Deflector`,params:[X(`bounce`,`Bounce`,1,0,10),q(`width`,`Width`,40),q(`length`,`Length`,40)]},ripple:{label:`Ripple`,prefix:`Ripple`,params:[q(`amplitude`,`Amplitude`,5,!0),{...q(`wavelength`,`Wave Length`,25),min:.001},X(`phase`,`Phase`,0,-1e6,1e6),X(`decay`,`Decay`,0,0,1e3),ch]},wave:{label:`Wave`,prefix:`Wave`,params:[q(`amplitude`,`Amplitude`,5,!0),{...q(`wavelength`,`Wave Length`,25),min:.001},X(`phase`,`Phase`,0,-1e6,1e6),X(`decay`,`Decay`,0,0,1e3),ch]}},uh=.1;function dh(e){let t=-e[8],n=-e[9],r=-e[10],i=Math.hypot(t,n,r)||1;return[t/i,n/i,r/i]}function fh(e,t){let n=0,r=0,i=0;for(let a of e){if(a.kind!==`gravity`&&a.kind!==`wind`)continue;let[e,o,s]=dh(a.matrix),c=Z(a.params,`strength`)*uh,l=a.kind===`wind`?Z(a.params,`turbulence`)*uh:0;n+=e*c+t[0]*l,r+=o*c+t[1]*l,i+=s*c+t[2]*l}return[n,r,i]}function ph(e,t,n,r){let i=e===`ripple`?Math.hypot(n,r):e===`wave`?r:void 0;if(i===void 0)return 0;let a=Math.max(.001,Z(t,`wavelength`)),o=Math.exp(-Z(t,`decay`)*Math.abs(i)/100);return Z(t,`amplitude`)*o*Math.sin(2*Math.PI*(i/a-Z(t,`phase`)))}var mh=[`spray`,`snow`],hh=e=>mh.includes(e),gh=1e4,_h=e=>({title:`Particles`,specs:[J(`count`,`Count`,100,1,gh),e,q(`speed`,`Speed`,10),X(`variation`,`Variation`,0,0,10)]}),vh={title:`Timing`,specs:[J(`start`,`Start`,0,-1e5,1e5),J(`life`,`Life`,30,1,1e5),J(`seed`,`Seed`,12345,0,99999)]},yh={title:`Emitter`,specs:[{...q(`width`,`Width`,20),min:.001},{...q(`length`,`Length`,20),min:.001}]},bh={title:`Tumble`,specs:[X(`tumble`,`Tumble`,0,0,1),X(`tumble_rate`,`Tumble Rate`,.1,0,10)]},xh={spray:{label:`Spray`,prefix:`Spray`,groups:[_h({...q(`drop_size`,`Drop Size`,2),min:.001}),vh,yh]},snow:{label:`Snow`,prefix:`Snow`,groups:[_h({...q(`flake_size`,`Flake Size`,2),min:.001}),bh,vh,yh]}},Sh=e=>xh[e].groups.flatMap(e=>e.specs);function Ch(e,t){let n=(Math.imul(e+1,2654435761)^Math.imul(t+1,2246822507))>>>0;return()=>{n=n+1831565813>>>0;let e=n;return e=Math.imul(e^e>>>15,e|1),e^=e+Math.imul(e^e>>>7,e|61),((e^e>>>14)>>>0)/4294967296}}var wh=8,Th=.001;function Eh(e,t,n,r,i){let a,o=new V;for(let s of e){let e=s.normal,c=.5*e.dot(r),l=e.dot(n),u=e.dot(o.copy(t).sub(s.origin)),d=[];if(Math.abs(c)<1e-12)Math.abs(l)>1e-12&&d.push(-u/l);else{let e=l*l-4*c*u;if(e>=0){let t=Math.sqrt(e);d.push((-l-t)/(2*c),(-l+t)/(2*c))}}for(let e of d.sort((e,t)=>e-t))if(!(e<=1e-6||e>i||a&&e>=a.at)&&(o.copy(t).addScaledVector(n,e).addScaledVector(r,.5*e*e).applyMatrix4(s.inverse),Math.abs(o.x)<=s.width/2&&Math.abs(o.y)<=s.length/2)){a={at:e,deflector:s};break}}return a}function Dh(e,t,n,r){let i=new H().setFromMatrix4(e.inverse),a=t.clone().applyMatrix4(e.inverse),o=n.clone().applyMatrix3(i),s=r.clone().applyMatrix3(i),c=1/0;for(let[t,n,r,i]of[[a.x,o.x,s.x,e.width/2],[a.y,o.y,s.y,e.length/2]])for(let e of[i,-i]){let i=.5*r,a=t-e,o=n*n-4*i*a,s=Math.abs(i)<1e-12?Math.abs(n)>1e-12?[-a/n]:[]:o<0?[]:[(-n-Math.sqrt(o))/(2*i),(-n+Math.sqrt(o))/(2*i)];for(let e of s)e>1e-9&&e<c&&(c=e)}return c}function Oh(e,t,n,r,i){let a=e.clone(),o=t.clone(),s=r;for(let e=0;e<wh&&i.length;e+=1){let t=Eh(i,a,o,n,s);if(!t)break;a.addScaledVector(o,t.at).addScaledVector(n,.5*t.at*t.at),o.addScaledVector(n,t.at);let r=t.deflector.normal,c=o.dot(r)<0?1:-1;o.addScaledVector(r,-(1+t.deflector.bounce)*o.dot(r)),s-=t.at;let l=-c*n.dot(r),u=o.dot(r);if(l>0&&(u*u<2*l*Th||e===wh-1)){o.addScaledVector(r,-u);let e=n.clone().addScaledVector(r,-n.dot(r)),i=Math.min(s,Dh(t.deflector,a,o,e));if(a.addScaledVector(o,i).addScaledVector(e,.5*i*i),o.addScaledVector(e,i),s-=i,s<=1e-9)return{p:a,v:o}}}return a.addScaledVector(o,s).addScaledVector(n,.5*s*s),o.addScaledVector(n,s),{p:a,v:o}}function kh(e,t,n,r,i){let a=Math.min(gh,Math.max(1,Math.round(Z(t,`count`)))),o=Math.max(1,Z(t,`life`)),s=Z(t,`start`),c=Z(t,`seed`),l=Z(t,`speed`),u=Z(t,`variation`),d=Z(t,`width`),f=Z(t,`length`),p=Z(t,e===`spray`?`drop_size`:`flake_size`),m=a/o,h=Math.max(0,Math.ceil((n-s-o)*m+1e-9)),g=Math.floor((n-s)*m+1e-9),_=r.clone().invert(),v=i.filter(e=>e.kind===`deflector`).map(e=>{let t=new U().fromArray(Array.from(e.matrix));return{origin:new V().setFromMatrixPosition(t),normal:new V().setFromMatrixColumn(t,2).normalize(),inverse:t.clone().invert(),width:Z(e.params,`width`),length:Z(e.params,`length`),bounce:Z(e.params,`bounce`)}}),y=[],b=[0],x=[],S=(...e)=>{x.push(...e),b.push(x.length)},C=new V,w=e=>(C.copy(e).applyMatrix4(_),y.push(C.x,C.y,C.z),y.length/3-1);for(let o=Math.max(h,g-a+1);o<=g;o+=1){let a=Ch(c,o),h=n-(s+o/m),g=new V((a()-.5)*d,(a()-.5)*f,0).applyMatrix4(r),_=new V(u*l*(a()-.5),u*l*(a()-.5),-l*(1+u*(a()-.5)*.5)),y=_.lengthSq()>0?_.clone().transformDirection(r).multiplyScalar(_.length()):_,b=new V(a()-.5,a()-.5,a()-.5).normalize(),{p:x,v:C}=Oh(g,y,new V(...fh(i,[b.x,b.y,b.z])),h,v);if(e===`spray`){let e=C.lengthSq()>1e-12?C.clone().normalize():new V(0,0,-1).transformDirection(r),t=new V(...Math.abs(e.z)<.9?[0,0,1]:[1,0,0]).cross(e).normalize().multiplyScalar(p*.15),n=e.clone().cross(t),i=w(x.clone().addScaledVector(e,p/2)),a=x.clone().addScaledVector(e,-p/2),[o,s,c]=[0,1,2].map(e=>{let r=e/3*Math.PI*2;return w(a.clone().addScaledVector(t,Math.cos(r)).addScaledVector(n,Math.sin(r)))});S(o,c,s),S(o,s,i),S(s,c,i),S(c,o,i)}else{let e=Z(t,`tumble`)*Math.PI*(a()-.5)*2,n=a()*Math.PI*2+Z(t,`tumble_rate`)*h*Z(t,`tumble`)*Math.PI*2,i=new U().makeRotationZ(n).multiply(new U().makeRotationX(e)),o=new V(1,0,0).applyMatrix4(i).transformDirection(r),s=new V(0,1,0).applyMatrix4(i).transformDirection(r),c=w(x),l=Array.from({length:12},(e,t)=>{let n=t/12*Math.PI*2,r=t%2?p/4:p/2;return w(x.clone().addScaledVector(o,Math.cos(n)*r).addScaledVector(s,Math.sin(n)*r))});for(let e=0;e<12;e+=2){let t=[c,l[(e+11)%12],l[e],l[e+1]];S(...t),S(...[...t].reverse())}}}return{positions:Float32Array.from(y),faceStarts:Uint32Array.from(b),faceVertices:Uint32Array.from(x),smoothing:new Uint32Array(b.length-1)}}var Ah=[`omni`,`spot`,`directional`,`area`,`sun`],jh={omni:`omni_light`,spot:`spot_light`,directional:`directional_light`,area:`area_light`,sun:`daylight`},Mh=[[`multiplier`,`Multiplier`],[`candela`,`Candela`],[`lumens`,`Lumens`]],Nh=[[`multiplier`,`Multiplier`],[`lux`,`Lux`]],Ph=1e7,Fh=e=>[Y(`on`,`On`,!0),Jl(`color`,`Color`,`#ffffff`),X(`kelvin`,`Kelvin`,6500,1667,25e3),ql(`units`,`Units`,e,`multiplier`),{...X(`intensity`,`Intensity`,1e3,0,Ph),step:10},X(`multiplier`,`Multiplier`,1,0,100),Y(`shadows`,`Cast Shadows`,!1)],Ih=Fh(Mh),Lh=[ql(`decay`,`Decay`,[[`none`,`None`],[`inverse`,`Inverse`],[`inverse_square`,`Inverse Square`]],`none`),{...q(`decay_start`,`Decay Start`,40),min:.001}],Rh=[J(`shadow_map_size`,`Shadow Map Size`,2048,128,8192),X(`sample_range`,`Sample Range`,4,0,50)],zh=q(`light_radius`,`Light Radius`,0),Bh=X(`spread`,`Spread (degrees)`,0,0,20),Vh=.5,Hh=[X(`hotspot`,`Hotspot (degrees)`,43,.5,180-2*Vh),X(`falloff`,`Falloff (degrees)`,45,1,180-Vh)],Uh=[{...q(`width`,`Width`,40),min:.001},{...q(`length`,`Length`,40),min:.001},{...Lh[1],default:100},Y(`visible`,`Show in Renders`,!0)],Wh=[Y(`on`,`On`,!0),X(`multiplier`,`Multiplier`,1,0,100),Y(`shadows`,`Cast Shadows`,!0)],Gh=[ql(`position`,`Position`,[[`date_time`,`Date and Time`],[`manual`,`Manual`]],`date_time`),J(`month`,`Month`,6,1,12),J(`day`,`Day`,21,1,31),X(`hour`,`Hour (solar time)`,12,0,24),X(`latitude`,`Latitude`,45,-90,90),Kl(`north`,`North Direction`,0)],Kh=[X(`azimuth`,`Azimuth`,180,0,360),X(`altitude`,`Altitude`,45,-10,90)],qh=[X(`turbidity`,`Turbidity`,3,1.7,10),Y(`sky`,`Sky`,!0),X(`sky_multiplier`,`Sky Multiplier`,1,0,100)],Jh={title:`General Parameters`,specs:Ih},Yh={title:`General Parameters`,specs:Fh(Nh)},Xh={title:`Attenuation`,specs:Lh},Zh=e=>({title:`Shadow Parameters`,specs:[...Rh,e]}),Qh={omni:[Jh,Xh,Zh(zh)],spot:[Jh,{title:`Spotlight Parameters`,specs:Hh},Xh,Zh(zh)],directional:[Yh,Zh(Bh)],area:[Jh,{title:`Area Light Parameters`,specs:Uh},{title:`Shadow Parameters`,specs:Rh}],sun:[{title:`General Parameters`,specs:Wh},{title:`Sun Position`,specs:Gh},{title:`Manual Position`,specs:Kh},{title:`Sky`,specs:qh},{title:`Shadow Parameters`,specs:Rh}]},$h={omni:Qh.omni.flatMap(e=>e.specs),spot:Qh.spot.flatMap(e=>e.specs),directional:Qh.directional.flatMap(e=>e.specs),area:Qh.area.flatMap(e=>e.specs),sun:Qh.sun.flatMap(e=>e.specs)},eg=e=>[`candela`,`lumens`,`lux`].includes(eu(e,`units`));function tg(e,t,n){if(n!==void 0&&(e===`omni`||e===`spot`))return n;if(e===`area`)return Math.PI;if(e!==`spot`)return 4*Math.PI;let r=e=>Math.cos(Z(t,e)*Math.PI/360);return 2*Math.PI*(1-(r(`falloff`)+Math.max(r(`hotspot`),r(`falloff`)))/2)}var ng=`camera`,rg=[X(`fov`,`FOV (degrees)`,45,1,175),{...q(`target_distance`,`Target Distance`,160),min:.001}];rg.filter(e=>e.key!==`target_distance`);var ig=`bone`,ag=[{...q(`length`,`Length`,10),min:.001},{...q(`width`,`Width`,4),min:.001}],og=`dummy`,sg=[{...q(`size`,`Size`,20),min:.001}],cg=`group`,lg=`target`,ug=[`smooth`,`linear`,`step`,`fast`,`slow`,`custom`],dg=[`position`,`rotation`,`scale`],fg={fps:30,start:0,end:100,extra:{}},pg={min:1,max:240};function mg(e){switch(e.type){case`primitive`:return Uf[e.kind].params;case`shape`:return eh[e.kind].params;case`spline`:return zm;case`loft`:return Bp;case`boolean`:return Zf;case`particles`:return Sh(e.kind);case`warp`:return lh[e.kind].params;case`light`:return $h[e.kind];case`camera`:return rg;case`dummy`:return sg;case`bone`:return ag;default:return[]}}var hg=e=>e?.type===`modifier`?e.kind===`morph`?ru(e.channels):Cf[e.kind].params:[],gg=[`position`,`rotation`],_g={position:`path`,rotation:`look_at`},vg={position:`Path`,rotation:`Look At`},yg=[[`x`,`X`],[`y`,`Y`],[`z`,`Z`]],bg={position:[{...X(`percent`,`% Along Path`,0,-1e3,1e3),step:.5},Y(`follow`,`Follow`,!1),Y(`bank`,`Bank`,!1),{...X(`bank_amount`,`Bank Amount`,.5,-100,100),step:.01},{...X(`smoothness`,`Smoothness`,.5,0,10),step:.01},Y(`constant_velocity`,`Constant Velocity`,!1),ql(`axis`,`Axis`,yg,`x`),Y(`flip`,`Flip`,!1)],rotation:[Kl(`roll`,`Roll`,0),ql(`axis`,`Axis`,yg,`x`),Y(`flip`,`Flip`,!1)]},xg=/^#[0-9a-f]{6}$/i;function Sg(e){if(typeof e==`number`)return[e];if(Array.isArray(e))return e;if(typeof e==`string`&&xg.test(e)){let t=Number.parseInt(e.slice(1),16);return[t>>16&255,t>>8&255,t&255]}}function Cg(e,t){if(typeof e==`number`)return t[0];if(Array.isArray(e))return[t[0],t[1],t[2]];let n=e=>Math.min(255,Math.max(0,Math.round(t[e]))).toString(16).padStart(2,`0`);return`#${n(0)}${n(1)}${n(2)}`}var wg=e=>Sg(e)?.length??0;function Tg(e,t){let n=e[t],r=Sg(n.value);if(!r)return{in:[],out:[]};let i=r.map(()=>0),a=e[t-1],o=e[t+1],s=a&&Sg(a.value),c=o&&Sg(o.value),l=a&&s?r.map((e,t)=>(e-s[t])/(n.frame-a.frame)):i,u=o&&c?r.map((e,t)=>(c[t]-e)/(o.frame-n.frame)):i,d=a&&o&&s&&c?r.map((e,t)=>(c[t]-s[t])/(o.frame-a.frame)):i,f=(e,t,n)=>{switch(e){case`linear`:return t;case`fast`:return t.map(e=>2*e);case`slow`:case`step`:return i;case`custom`:return n&&n.length===r.length?n:d;default:return d}};return{in:f(n.inTangent,l,n.inSlope),out:f(n.outTangent,u,n.outSlope)}}function Eg(e,t){let n=e[0],r=e[e.length-1];if(t<=n.frame)return n.value;if(t>=r.frame)return r.value;let i=0,a=e.length-1;for(;a-i>1;){let n=i+a>>1;e[n].frame<=t?i=n:a=n}let o=e[i],s=e[a],c=Sg(o.value),l=Sg(s.value);if(o.outTangent===`step`||s.inTangent===`step`||!c||!l)return o.value;let u=s.frame-o.frame,d=(t-o.frame)/u,f=Tg(e,i).out,p=Tg(e,a).in,m=d*d,h=m*d,g=2*h-3*m+1,_=h-2*m+d,v=-2*h+3*m,y=h-m;return Cg(o.value,c.map((e,t)=>g*e+_*u*f[t]+v*l[t]+y*u*p[t]))}var Dg=[`constant`,`cycle`,`loop`,`ping_pong`,`linear`,`relative_repeat`],Og=(e,t)=>e-Math.floor(e/t)*t;function kg(e,t,n){let r=e[0],i=e[e.length-1],a=i.frame-r.frame;if(!n||e.length<2||a<=0||t>=r.frame&&t<=i.frame)return Eg(e,t);let o=n[t<r.frame?0:1],s=Sg(r.value),c=Sg(i.value);switch(s&&c?o:o===`constant`?`constant`:`cycle`){case`cycle`:return Eg(e,r.frame+Og(t-r.frame,a));case`ping_pong`:{let n=Og(t-r.frame,2*a);return Eg(e,r.frame+(n<=a?n:2*a-n))}case`loop`:{let n=a/(e.length-1),o=Og(t-r.frame,a+n);if(o<=a)return Eg(e,r.frame+o);let l=(o-a)/n;return Cg(i.value,c.map((e,t)=>e+(s[t]-e)*l))}case`linear`:{let[n,a,o]=t>i.frame?[i,Tg(e,e.length-1).in,i.frame]:[r,Tg(e,0).out,r.frame],s=Sg(n.value);return Cg(n.value,s.map((e,n)=>e+(a[n]??0)*(t-o)))}case`relative_repeat`:{let n=Math.floor((t-r.frame)/a),i=Sg(Eg(e,r.frame+Og(t-r.frame,a)));return Cg(r.value,i.map((e,t)=>e+n*(c[t]-s[t])))}default:return Eg(e,t)}}var Ag=(e,t,n,r)=>Xl(e,kg(t,n,r)),jg=(e,t)=>e[0]===t[0]&&e[1]===t[1]&&e[2]===t[2],Mg=(e,t)=>Object.keys(e).length===Object.keys(t).length&&Object.keys(e).every(n=>e[n]===t[n]),Ng=new WeakMap;function Pg(e,t,n,r,i,a=``){if(!t)return e;let o=e;for(let[e,s]of Object.entries(t)){let t=n.find(t=>t.key===e);if(!t||s.length===0)continue;let c=Ag(t,s,r,i?.[`${a}${e}`]);c!==o[e]&&(o={...o,[e]:c})}return o}function Fg(e,t){let n=e.animation;if(!n)return e;let r=Ng.get(e),i=e.transform;for(let e of dg){let r=n[e];if(!r?.length)continue;let a=kg(r,t,n.ranges?.[e]);jg(a,i[e])||(i={...i,[e]:a})}i!==e.transform&&r&&dg.every(e=>jg(r.transform[e],i[e]))&&(i=r.transform);let a=`params`in e?Pg(e.params,n.params,mg(e),t,n.ranges,`param/`):void 0;a&&r&&`params`in r&&a!==e.params&&Mg(r.params,a)&&(a=r.params);let o=`modifiers`in e?e.modifiers:void 0;if(o&&n.modifiers){let e=r&&`modifiers`in r?r.modifiers:void 0,i=o.map((r,i)=>{let a=n.modifiers[r.id];if(!a||r.type!==`modifier`)return r;let o=Pg(r.params,a,Cf[r.kind].params,t,n.ranges,`modifier/${r.id}/`);if(o===r.params)return r;let s=e?.[i];return s?.type===`modifier`&&s.id===r.id&&Mg(s.params,o)?s:{...r,params:o}});i.some((e,t)=>e!==o[t])&&(o=i)}let s=e.motion;if(s&&n.motion){let i=r?.motion;for(let e of gg){let r=s[e],a=n.motion[e];if(!r||!a)continue;let o=Pg(r.params,a,bg[e],t,n.ranges,`motion/${e}/`);if(o===r.params)continue;let c=i?.[e];s={...s,[e]:c&&c.node===r.node&&Mg(c.params,o)?c:{...r,params:o}}}i&&s!==e.motion&&gg.every(e=>s[e]===i[e])&&(s=i)}if(i===e.transform&&a===(`params`in e?e.params:void 0)&&o===(`modifiers`in e?e.modifiers:void 0)&&s===e.motion)return e;if(r&&r.transform===i&&(`params`in r?r.params:void 0)===a&&(`modifiers`in r?r.modifiers:void 0)===o&&r.motion===s)return r;let c={...e,transform:i,...a?{params:a}:{},...o?{modifiers:o}:{},...s?{motion:s}:{}};return Ng.set(e,c),c}var Ig=new WeakMap;function Lg(e,t){let n=Ig.get(e);if(n?.frame===t)return n.scene;let r=!1,i=e.nodes.map(e=>{if(e.type===`foreign`||!e.animation)return e;let n=Fg(e,t);return n!==e&&(r=!0),n}),a=r?{...e,nodes:i}:e;return e.nodes.some(e=>e.type===`particles`)&&(a={...a,now:t}),Ig.set(e,{frame:t,scene:a}),a}var Rg=class extends Error{},zg=e=>typeof e==`object`&&!!e&&!Array.isArray(e),Bg=e=>Array.isArray(e)&&e.length===3&&e.every(e=>typeof e==`number`&&Number.isFinite(e)),Vg=e=>typeof e==`boolean`||typeof e==`string`||typeof e==`number`&&Number.isFinite(e);function Hg(e,t,n){if(e===void 0)return;if(!zg(e))throw new Rg(`The animation of ${t} is malformed.`);let r={};for(let i of dg)e[i]!==void 0&&(r[i]=Kg(e[i],`The ${i} keys of ${t}`,e=>Bg(e)&&n.vector(i,e)));if(e.params!==void 0&&(r.params=Ug(e.params,t,n.params)),e.modifiers!==void 0){if(!zg(e.modifiers))throw new Rg(`The modifier keys of ${t} are malformed.`);r.modifiers=Object.fromEntries(Object.entries(e.modifiers).map(([e,r])=>[e,Ug(r,`${t} (${e})`,n.modifier(e))]))}if(e.motion!==void 0){if(!zg(e.motion))throw new Rg(`The controller keys of ${t} are malformed.`);r.motion=Object.fromEntries(Object.entries(e.motion).map(([e,r])=>{if(!n.motion.has(e))throw new Rg(`${t} has keys for a controller it does not have.`);return[e,Ug(r,`${t} (${vg[e]})`,bg[e])]}))}if(e.ranges!==void 0){let n=zg(e.ranges)?Object.entries(e.ranges):void 0;if(!n||n.length>1e4||!n.every(([e,t])=>e.length<=200&&Array.isArray(t)&&t.length===2&&t.every(e=>Dg.includes(e))))throw new Rg(`The out-of-range types of ${t} are malformed.`);r.ranges=Object.fromEntries(n)}let i=Object.fromEntries(Object.entries(e).filter(([e])=>!dg.includes(e)&&![`params`,`modifiers`,`motion`,`ranges`].includes(e)));return Object.keys(i).length&&(r.extra=i),r}function Ug(e,t,n){if(!zg(e))throw new Rg(`The parameter keys of ${t} are malformed.`);return Object.fromEntries(Object.entries(e).map(([e,r])=>{let i=n.find(t=>t.key===e);return[e,Kg(r,`The ${e} keys of ${t}`,i?e=>Vg(e)&&Xl(i,e)===e:Vg)]}))}var Wg=[`smooth`,`linear`,`step`],Gg=1e9;function Kg(e,t,n){if(!Array.isArray(e)||e.length>1e5)throw new Rg(`${t} are malformed.`);let r=-1/0,i=[];return e.map((e,a)=>{if(!Array.isArray(e)||e.length<2||e.length>3)throw new Rg(`${t} are malformed.`);let[o,s,c]=e;if(!Number.isSafeInteger(o)||Math.abs(o)>1e6||o<=r)throw new Rg(`${t} need whole frames in order.`);if(!n(s))throw new Rg(`${t} hold a value out of range.`);r=o;let l={frame:o,value:Array.isArray(s)?[s[0],s[1],s[2]]:s,inTangent:`smooth`,outTangent:`smooth`};if(c===void 0)return l;if(typeof c==`string`){if(!Wg.includes(c))throw new Rg(`${t} name an unknown tangent.`);return i[a]=c,{...l,outTangent:c}}if(!zg(c))throw new Rg(`${t} name their tangents in a malformed way.`);let u=e=>{if(e===void 0)return`smooth`;if(!ug.includes(e))throw new Rg(`${t} name an unknown tangent.`);return e},d=e=>{if(e!==void 0){if(!Array.isArray(e)||e.length!==wg(s)||!e.every(e=>typeof e==`number`&&Number.isFinite(e)&&Math.abs(e)<=Gg))throw new Rg(`${t} hold a malformed slope.`);return e}},f=d(c.in_slope),p=d(c.out_slope);return{...l,inTangent:u(c.in),outTangent:u(c.out),...f?{inSlope:f}:{},...p?{outSlope:p}:{}}}).map((e,t)=>{let n=i[t-1];return n&&n!==`smooth`&&e.inTangent===`smooth`?{...e,inTangent:n}:e})}function qg(e){if(e===void 0)return fg;if(!zg(e))throw new Rg(`The time settings are malformed.`);let t=e.fps??fg.fps,n=e.start??fg.start,r=e.end??fg.end;if(typeof t!=`number`||!Number.isFinite(t)||t<pg.min||t>pg.max)throw new Rg(`The frame rate must be from ${pg.min} to ${pg.max} frames per second.`);if(!Number.isSafeInteger(n)||!Number.isSafeInteger(r)||Math.abs(n)>1e6||Math.abs(r)>1e6||r<=n)throw new Rg(`The animation must end on a whole frame after the one it starts on.`);return{fps:t,start:n,end:r,extra:Object.fromEntries(Object.entries(e).filter(([e])=>![`fps`,`start`,`end`].includes(e)))}}var Jg={position:[0,0,0],rotation:[0,0,0],scale:[1,1,1]},Yg=`editable_mesh`,Xg=`editable_spline`,Zg=`loft`,Qg=`boolean`,$g=1e6,e_=e=>e.type===`primitive`||e.type===`mesh`||e.type===`shape`||e.type===`spline`||e.type===`loft`||e.type===`boolean`||e.type===`particles`,t_=e=>e.type===`shape`||e.type===`spline`,n_=1e9,r_={min:1e-6,max:1e6};function i_(e){let t=Math.round(e*1e9)/1e9;return t===0?0:t}function a_(e){return i_(Math.min(n_,Math.max(-1e9,e)))}function o_(e){let t=Math.min(r_.max,Math.max(r_.min,Math.abs(e)));return e<0?-t:t}function s_(e){return e.trim()!==``&&e.length<=120&&!/[\u0000-\u001f\u007f]/.test(e)}var c_=new Uint32Array([1116352408,1899447441,3049323471,3921009573,961987163,1508970993,2453635748,2870763221,3624381080,310598401,607225278,1426881987,1925078388,2162078206,2614888103,3248222580,3835390401,4022224774,264347078,604807628,770255983,1249150122,1555081692,1996064986,2554220882,2821834349,2952996808,3210313671,3336571891,3584528711,113926993,338241895,666307205,773529912,1294757372,1396182291,1695183700,1986661051,2177026350,2456956037,2730485921,2820302411,3259730800,3345764771,3516065817,3600352804,4094571909,275423344,430227734,506948616,659060556,883997877,958139571,1322822218,1537002063,1747873779,1955562222,2024104815,2227730452,2361852424,2428436474,2756734187,3204031479,3329325298]),l_=(e,t)=>e>>>t|e<<32-t;function u_(e,t,n,r){for(let e=0;e<16;e+=1){let i=r+e*4;t[e]=n[i]<<24|n[i+1]<<16|n[i+2]<<8|n[i+3]}for(let e=16;e<64;e+=1){let n=t[e-15],r=t[e-2],i=l_(n,7)^l_(n,18)^n>>>3,a=l_(r,17)^l_(r,19)^r>>>10;t[e]=t[e-16]+i+t[e-7]+a|0}let i=e[0],a=e[1],o=e[2],s=e[3],c=e[4],l=e[5],u=e[6],d=e[7];for(let e=0;e<64;e+=1){let n=d+(l_(c,6)^l_(c,11)^l_(c,25))+(c&l^~c&u)+c_[e]+t[e]|0,r=(l_(i,2)^l_(i,13)^l_(i,22))+(i&a^i&o^a&o)|0;d=u,u=l,l=c,c=s+n|0,s=o,o=a,a=i,i=n+r|0}e[0]+=i,e[1]+=a,e[2]+=o,e[3]+=s,e[4]+=c,e[5]+=l,e[6]+=u,e[7]+=d}function d_(e){let t=new Uint32Array([1779033703,3144134277,1013904242,2773480762,1359893119,2600822924,528734635,1541459225]),n=new Uint32Array(64),r=Math.floor(e.length/64)*64;for(let i=0;i<r;i+=64)u_(t,n,e,i);let i=e.length-r,a=new Uint8Array(i<56?64:128);a.set(e.subarray(r)),a[i]=128;let o=new DataView(a.buffer);o.setUint32(a.length-8,Math.floor(e.length/536870912)),o.setUint32(a.length-4,e.length*8>>>0);for(let e=0;e<a.length;e+=64)u_(t,n,a,e);let s=new Uint8Array(32),c=new DataView(s.buffer);for(let e=0;e<8;e+=1)c.setUint32(e*4,t[e]);return s}var f_=class extends Error{};async function p_(e){let t=globalThis.crypto?.subtle;return t?new Uint8Array(await t.digest(`SHA-256`,e)):d_(e)}async function m_(e,t){let n=await p_(e);if(t&&e.byteLength>=512){let t=await g_(e,new CompressionStream(`deflate`),2**53-1);if(t.byteLength<e.byteLength)return{stored:t,flags:1,rawLength:e.byteLength,sha256:n}}return{stored:e,flags:0,rawLength:e.byteLength,sha256:n}}async function h_(e,t,n,r,i){if(!Number.isSafeInteger(n)||n<0||n>i)throw new f_(`The chunk is larger than this release can read.`);if(r.byteLength!==32)throw new f_(`The chunk digest is malformed.`);let a;if(a=t&1?await g_(e,new DecompressionStream(`deflate`),n):e,a.byteLength!==n)throw new f_(`The chunk length does not match its header.`);if(!(await p_(a)).every((e,t)=>e===r[t]))throw new f_(`The chunk failed its integrity check.`);return a}async function g_(e,t,n){let r=new ReadableStream({start(t){t.enqueue(e),t.close()}}).pipeThrough(t).getReader(),i=[],a=0;try{for(;;){let{value:e,done:t}=await r.read();if(t)break;if(a+=e.byteLength,a>n)throw new f_(`The chunk expands beyond its declared length.`);i.push(e)}}catch(e){throw await r.cancel().catch(()=>void 0),e instanceof f_?e:new f_(`The chunk could not be decompressed.`)}let o=new Uint8Array(a),s=0;for(let e of i)o.set(e,s),s+=e.byteLength;return o}var __=128*1024*1024,v_=4096,y_=[`image/png`,`image/jpeg`,`image/webp`,`image/gif`,`image/bmp`,`image/avif`],b_=e=>typeof e==`string`&&y_.includes(e),x_=class extends Error{},S_=e=>Array.from(e,e=>e.toString(16).padStart(2,`0`)).join(``);function C_(e){return(e.split(/[\\/]/).pop().replace(/[\u0000-\u001f\u007f]/g,``).trim()||`image`).slice(0,120)}async function w_(e,t=v_,n=!1){if(!e.bytes)throw new x_(`${e.name} is missing from the scene file.`);if(typeof createImageBitmap!=`function`)throw new x_(`This browser cannot draw pictures here.`);let r=new Blob([e.bytes],{type:e.mediaType}),i;try{i=await createImageBitmap(r,{imageOrientation:`flipY`,premultiplyAlpha:`none`,...n?{colorSpaceConversion:`none`}:{}})}catch{throw new x_(`This browser cannot draw ${e.name}.`)}let a=Math.min(1,t/Math.max(i.width,i.height));if(a===1)return i;try{return await createImageBitmap(i,{resizeWidth:Math.max(1,Math.round(i.width*a)),resizeHeight:Math.max(1,Math.round(i.height*a)),resizeQuality:`high`})}finally{i.close()}}var T_=[`bitmap`,`checker`,`noise`,`gradient`,`bricks`,`marble`,`wood`],E_=e=>typeof e==`string`&&T_.includes(e),D_=[`diffuse`,`glossiness`,`metalness`,`self_illumination`,`opacity`,`bump`,`normal`],O_=(e,t=e)=>[X(`u_tile`,`U Tile`,e,.001,1e4),X(`v_tile`,`V Tile`,t,.001,1e4)],k_={bitmap:[...O_(1),ql(`mono`,`Mono Channel`,[[`intensity`,`RGB`],[`red`,`Red`],[`green`,`Green`],[`blue`,`Blue`],[`alpha`,`Alpha`]],`intensity`),Y(`invert`,`Invert`,!1)],checker:[Jl(`color1`,`Color 1`,`#1e1e1e`),Jl(`color2`,`Color 2`,`#e6e6e6`),...O_(4)],noise:[Jl(`color1`,`Color 1`,`#1e1e1e`),Jl(`color2`,`Color 2`,`#e6e6e6`),ql(`kind`,`Noise Type`,[[`regular`,`Regular`],[`fractal`,`Fractal`],[`turbulence`,`Turbulence`]],`fractal`),X(`size`,`Size`,25,1,100),J(`levels`,`Levels`,4,1,8),J(`seed`,`Seed`,0,0,9999),...O_(1)],gradient:[Jl(`color1`,`Color 1`,`#000000`),Jl(`color2`,`Color 2`,`#808080`),Jl(`color3`,`Color 3`,`#ffffff`),X(`position`,`Color 2 Position`,50,1,99),ql(`shape`,`Gradient Type`,[[`linear`,`Linear`],[`radial`,`Radial`]],`linear`),...O_(1)],bricks:[Jl(`brick`,`Brick Color`,`#9c4a2e`),Jl(`mortar`,`Mortar Color`,`#cfc9bd`),J(`rows`,`Rows`,8,1,64),J(`columns`,`Columns`,4,1,64),X(`mortar_width`,`Mortar (%)`,6,0,30),X(`variation`,`Color Variance (%)`,15,0,100),...O_(1)],marble:[Jl(`color1`,`Base Color`,`#e8e3d6`),Jl(`color2`,`Vein Color`,`#4f4f55`),X(`size`,`Size`,30,1,100),X(`width`,`Vein Width`,25,1,100),J(`seed`,`Seed`,0,0,9999),...O_(1)],wood:[Jl(`color1`,`Color 1`,`#c48a4d`),Jl(`color2`,`Color 2`,`#6e3f1d`),J(`rings`,`Grain Density`,12,1,64),X(`noise`,`Grain Noise`,35,0,100),J(`seed`,`Seed`,0,0,9999),...O_(1)]},A_=class extends Error{},j_=/^[0-9a-f]{64}$/,M_=new Set([`type`,`params`,`image`]);function N_(e,t,n=new Map){if(typeof e!=`object`||!e||Array.isArray(e))throw new A_(`${t} is malformed.`);let r=e;if(!E_(r.type))throw new A_(`${t} has an unknown type.`);let i=r.params??{};if(typeof i!=`object`||!i||Array.isArray(i))throw new A_(`${t} has malformed parameters.`);let a;try{a=Zl(k_[r.type],i)}catch(e){throw new A_(`${t}: ${e instanceof Ul?e.message:`invalid parameters.`}`)}let o=Object.fromEntries(Object.entries(r).filter(([e])=>!M_.has(e))),s={type:r.type,params:a.params,extraParams:a.extra,extra:o};if(r.image===void 0)return s;if(r.type!==`bitmap`)throw new A_(`${t} is not a bitmap but names a picture.`);return{...s,image:P_(r.image,t,n)}}function P_(e,t,n){if(typeof e!=`object`||!e||Array.isArray(e))throw new A_(`${t} names its picture in a malformed way.`);let r=e;if(typeof r.name!=`string`||C_(r.name)!==r.name)throw new A_(`${t} has a picture with an invalid name.`);if(!b_(r.media_type))throw new A_(`${t} has a picture of an unknown type.`);if(typeof r.sha256!=`string`||!j_.test(r.sha256))throw new A_(`${t} has a picture with an invalid digest.`);let i=n.get(r.sha256);return{name:r.name,mediaType:r.media_type,sha256:r.sha256,...i?{bytes:i}:{}}}var F_=[Jl(`diffuse`,`Diffuse`,`#969696`),X(`specular_level`,`Specular Level`,30,0,100),X(`glossiness`,`Glossiness`,30,0,100),X(`self_illumination`,`Self-Illumination`,0,0,100),X(`opacity`,`Opacity`,100,0,100),X(`metalness`,`Metalness`,0,0,100)],I_=[X(`reflection`,`Reflection`,0,0,100),X(`refraction`,`Refraction`,0,0,100),X(`ior`,`Index of Refraction`,1.5,1,2.33),Jl(`absorption_color`,`Absorption Color`,`#ffffff`),X(`absorption_depth`,`Absorption Depth`,0,0,1e6)],L_=[X(`coat`,`Coat`,0,0,100),X(`coat_glossiness`,`Coat Glossiness`,90,0,100),X(`sheen`,`Sheen`,0,0,100),Jl(`sheen_color`,`Sheen Color`,`#ffffff`),X(`sheen_glossiness`,`Sheen Glossiness`,50,0,100)],R_={diffuse:X(`diffuse_amount`,`Diffuse Color Amount`,100,0,100),glossiness:X(`glossiness_amount`,`Glossiness Amount`,100,0,100),metalness:X(`metalness_amount`,`Metalness Amount`,100,0,100),self_illumination:X(`self_illumination_amount`,`Self-Illumination Amount`,100,0,100),opacity:X(`opacity_amount`,`Opacity Amount`,100,0,100),bump:X(`bump_amount`,`Bump Amount`,30,0,100),normal:X(`normal_amount`,`Normal Amount`,100,0,100)},z_=Y(`normal_flip_green`,`Flip Green (Y)`,!1),B_=[...F_,...I_,...L_,...D_.map(e=>R_[e]),z_],V_=class extends Error{},H_=/^[A-Za-z0-9_-]{1,40}$/,U_=new Set([`id`,`name`,`params`,`maps`,`subs`]);function W_(e,t=new Map){if(typeof e!=`object`||!e||Array.isArray(e))throw new V_(`A material is malformed.`);let n=e;if(typeof n.id!=`string`||!H_.test(n.id))throw new V_(`A material has no valid id.`);let r=typeof n.name==`string`?n.name:``;if(r.trim()===``||r.length>120||/[\u0000-\u001f\u007f]/.test(r))throw new V_(`Material ${n.id} has an invalid name.`);let i=n.params===void 0?{}:n.params;if(typeof i!=`object`||!i||Array.isArray(i))throw new V_(`Material ${r} has malformed parameters.`);let a;try{a=Zl(B_,i)}catch(e){throw new V_(`${r}: ${e instanceof Ul?e.message:`invalid parameters.`}`)}let{maps:o,extraMaps:s}=K_(n.maps,r,t);return{id:n.id,name:r,params:a.params,extraParams:a.extra,extra:Object.fromEntries(Object.entries(n).filter(([e])=>!U_.has(e))),...Object.keys(o).length?{maps:o}:{},...Object.keys(s).length?{extraMaps:s}:{},...G_(n.subs,n.id,r)}}function G_(e,t,n){if(e===void 0)return{};if(!(Array.isArray(e)&&e.length>=1&&e.length<=1e3&&e.every(e=>typeof e==`object`&&!!e&&typeof e.name==`string`&&e.name.length<=120&&(e.material===void 0||typeof e.material==`string`&&H_.test(e.material)))))throw new V_(`The sub-materials of ${n} are malformed.`);return{subs:e.map(e=>({name:e.name,...e.material&&e.material!==t?{material:e.material}:{}}))}}function K_(e,t,n){let r={},i={};if(e===void 0)return{maps:r,extraMaps:i};if(typeof e!=`object`||!e||Array.isArray(e))throw new V_(`Material ${t} has malformed maps.`);for(let[a,o]of Object.entries(e)){let e=D_.includes(a),s=typeof o==`object`&&o?o.type:void 0;if(!e||!E_(s)){i[a]=o;continue}try{r[a]=N_(o,`The ${a} map of ${t}`,n)}catch(e){throw new V_(e instanceof A_?e.message:`The ${a} map of ${t} is malformed.`)}}return{maps:r,extraMaps:i}}function q_(e,t){return e?.subs?e.subs.map(e=>{let n=e.material===void 0?void 0:t.get(e.material);return n&&!n.subs?n:void 0}):[e]}var J_=(e,t)=>t<=1?0:(e-1)%t;function Y_(e){return{color:$l(e,`diffuse`),roughness:Math.min(1,Math.max(.03,1-Z(e,`glossiness`)/100)),metalness:Z(e,`metalness`)/100,specularIntensity:Z(e,`specular_level`)/100,emissive:Z(e,`self_illumination`)/100,opacity:Z(e,`opacity`)/100,reflection:Z(e,`reflection`)/100,refraction:Z(e,`refraction`)/100,ior:Z(e,`ior`)||1.5,absorptionColor:$l(e,`absorption_color`),absorptionDepth:Z(e,`absorption_depth`),coat:Z(e,`coat`)/100,coatRoughness:Math.min(1,Math.max(.03,1-Z(e,`coat_glossiness`)/100)),sheen:Z(e,`sheen`)/100,sheenColor:$l(e,`sheen_color`),sheenRoughness:Math.min(1,Math.max(.07,1-Z(e,`sheen_glossiness`)/100))}}var X_=`The faces below changed since they were unwrapped; Reset UVWs or Flatten Mapping maps them afresh.`,Z_=(e,t,n)=>t.length===e.faceVertices.length*2&&(n===void 0||n===_u(e));function Q_(e,t,n){return t?Z_(e,t,n)?{mesh:{...e,uvs:t}}:{mesh:e,note:X_}:{mesh:e}}function $_(e){let t=new Uint32Array(e.buffer,e.byteOffset,e.length),n=2166136261;for(let e of t)n=Math.imul(n^e,16777619);return n>>>0}function ev(e){if(typeof e!=`string`||!/^[A-Za-z0-9+/]*={0,2}$/.test(e))return;let t=Uint8Array.from(atob(e),e=>e.charCodeAt(0));if(t.length%8!=0)return;let n=new DataView(t.buffer),r=Float32Array.from({length:t.length/4},(e,t)=>n.getFloat32(t*4,!0));return r.every(e=>Number.isFinite(e)&&Math.abs(e)<=1e6)?r:void 0}var $=class extends Error{},tv=/^[A-Za-z0-9_-]{1,40}$/,nv=/^#[0-9a-f]{6}$/i,rv=new Set([`id`,`name`,`kind`,`params`,`transform`,`color`,`hidden`,`frozen`,`modifiers`,`material`,`parent`,`offset`,`animation`,`motion`,`instance`,`ik`,`skin`,`warps`]),iv=new Set([`id`,`name`,`kind`,`mesh`,`transform`,`color`,`hidden`,`frozen`,`modifiers`,`material`,`parent`,`offset`,`animation`,`motion`,`instance`,`ik`,`skin`,`warps`,`face_ids`]),av=new Set([...rv,`splines`]),ov=new Set([...rv,`path`,`sections`,`deformations`]),sv=new Set([...rv,`operands`]),cv=1e5,lv=new Set([`id`,`name`,`kind`,`params`,`transform`,`hidden`,`frozen`,`parent`,`animation`,`motion`,`instance`,`ik`]),uv=new Set([...lv,`profile`]),dv=new Set([`id`,`name`,`kind`,`open`,`transform`,`hidden`,`frozen`,`parent`,`animation`,`motion`,`ik`]),fv=new Set([`id`,`name`,`kind`,`transform`,`hidden`,`frozen`,`parent`,`animation`,`motion`,`ik`]),pv=new Set([`kind`,`node`,`params`]),mv=new Map(Ah.map(e=>[jh[e],e])),hv=new Set([`id`,`kind`,`enabled`,`params`,`uvs`,`uvs_topology`,`uvs_checksum`,`pins`,`channels`,`lattice`,`map`]);function gv(e,t=new Map,n=0){if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`A scene node is malformed.`);let r=e,i=typeof r.id==`string`&&tv.test(r.id)?r.id:void 0,a=typeof r.name==`string`?r.name:``;if(!i)throw new $(`A scene node has no valid id.`);let o=r.kind===Yg,s=r.kind===Xg,c=r.kind===Zg,l=r.kind===Qg,u=mv.get(String(r.kind)),d=r.kind===ng,f=r.kind===og,p=r.kind===cg,m=r.kind===lg,h=r.kind===ig,g=oh(String(r.kind))?r.kind:void 0,_=hh(String(r.kind))?r.kind:void 0;if(!o&&!s&&!c&&!l&&!u&&!d&&!f&&!h&&!g&&!_&&!p&&!m&&!Wf(r.kind)&&!th(r.kind))return{type:`foreign`,id:i,name:a||i,kind:String(r.kind??`unknown`),raw:r};if(!s_(a))throw new $(`Node ${i} has an invalid name.`);for(let e of[`hidden`,`frozen`])if(r[e]!==void 0&&typeof r[e]!=`boolean`)throw new $(`Node ${a} has an invalid ${e} flag.`);if(r.parent!==void 0&&(typeof r.parent!=`string`||!tv.test(r.parent)||r.parent===i))throw new $(`Node ${a} names an invalid parent.`);let v={id:i,name:a,transform:Rv(r.transform,a),hidden:r.hidden===!0,frozen:r.frozen===!0,...typeof r.parent==`string`?{parent:r.parent}:{},...kv(r.motion,i,a),...Dv(r.ik,i,a)};if(p){if(r.open!==void 0&&typeof r.open!=`boolean`)throw new $(`Group ${a} has an invalid open flag.`);let e=Object.fromEntries(Object.entries(r).filter(([e])=>!dv.has(e)));return{type:`group`,...v,...vv(r.animation,a,[],[],v.motion),open:r.open===!0,extra:e}}if(m){let e=Object.fromEntries(Object.entries(r).filter(([e])=>!fv.has(e)));return{type:`target`,...v,...vv(r.animation,a,[],[],v.motion),extra:e}}if(u||d||f||h||g){let e=u?$h[u]:d?rg:h?ag:g?lh[g].params:sg,t=Av(e,r.params,a),n=u===`omni`||u===`spot`,i=Object.fromEntries(Object.entries(r).filter(([e])=>!(n?uv:lv).has(e))),o={...v,...vv(r.animation,a,e,[],v.motion),...Ov(r.instance,a),params:t.params,extraParams:t.extra,extra:i};return u?{type:`light`,...o,kind:u,...n&&r.profile!==void 0?{profile:Iv(r.profile,a)}:{}}:d?{type:`camera`,...o}:h?{type:`bone`,...o}:g?{type:`warp`,...o,kind:g}:{type:`dummy`,...o}}if(typeof r.color!=`string`||!nv.test(r.color))throw new $(`Node ${a} has an invalid colour.`);if(r.material!==void 0&&(typeof r.material!=`string`||!tv.test(r.material)))throw new $(`Node ${a} names an invalid material.`);let y=jv(r.modifiers,a),b={...v,color:Number.parseInt(r.color.slice(1),16),modifiers:y,...Ov(r.instance,a),...Cv(r.skin,i,a),...Ev(r.warps,i,a),...typeof r.material==`string`?{material:r.material}:{},...r.offset===void 0?{}:{offset:Rv(r.offset,a,`pivot offset`)}};if(o){let e=typeof r.mesh==`string`?t.get(r.mesh):void 0;if(!e)throw new $(`The mesh data of ${a} is missing from the file.`);let n=Tv(r.face_ids,e,a);return{type:`mesh`,...b,...vv(r.animation,a,[],y,v.motion),mesh:n,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!iv.has(e)))}}if(s){let e=Av(zm,r.params,a);return{type:`spline`,...b,...vv(r.animation,a,zm,y,v.motion),shape:Mv(r.splines,a),params:e.params,extraParams:e.extra,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!av.has(e)))}}if(c){let e=Av(Bp,r.params,a);return{type:`loft`,...b,...vv(r.animation,a,Bp,y,v.motion),params:e.params,extraParams:e.extra,path:Nv(r.path,a),sections:Pv(r.sections,a),deformations:Fv(r.deformations,a),extra:Object.fromEntries(Object.entries(r).filter(([e])=>!ov.has(e)))}}if(l){let e=Av(Zf,r.params,a);if(!Array.isArray(r.operands)||r.operands.length!==2||n>=16)throw new $(`The operands of ${a} are malformed.`);let i=r.operands.map(e=>gv(e,t,n+1));if(!i.every(e_))throw new $(`An operand of ${a} is not an object with geometry.`);return{type:`boolean`,...b,...vv(r.animation,a,Zf,y,v.motion),params:e.params,extraParams:e.extra,operands:i,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!sv.has(e)))}}if(_){let e=Sh(_),t=Av(e,r.params,a);return{type:`particles`,...b,...vv(r.animation,a,e,y,v.motion),kind:_,params:t.params,extraParams:t.extra,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!rv.has(e)))}}if(th(r.kind)){let e=r.kind,t=Av(eh[e].params,r.params,a);return{type:`shape`,...b,...vv(r.animation,a,eh[e].params,y,v.motion),kind:e,params:t.params,extraParams:t.extra,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!rv.has(e)))}}let x=r.kind,S=Av(Uf[x].params,r.params,a);return{type:`primitive`,...b,...vv(r.animation,a,Uf[x].params,y,v.motion),kind:x,params:S.params,extraParams:S.extra,extra:Object.fromEntries(Object.entries(r).filter(([e])=>!rv.has(e)))}}var _v={position:e=>Math.abs(e)<=n_,rotation:e=>Math.abs(e)<=1e6,scale:e=>Math.abs(e)>=r_.min&&Math.abs(e)<=r_.max};function vv(e,t,n,r,i){try{let a=Hg(e,t,{vector:(e,t)=>t.every(_v[e]),params:n,modifier:e=>hg(r.find(t=>t.id===e)),motion:new Set(gg.filter(e=>i?.[e]))});return a?{animation:a}:{}}catch(e){throw new $(e instanceof Rg?e.message:`The animation of ${t} is malformed.`)}}var yv=e=>typeof e==`string`&&/^[A-Za-z0-9+/]*={0,2}$/.test(e)?Uint8Array.from(atob(e),e=>e.charCodeAt(0)):void 0;function bv(e){if(!Array.isArray(e)||e.length>100)return;let t=[];for(let n of e){let e=typeof n==`object`&&n&&!Array.isArray(n)?n:{},{slot:r,name:i}=e;if(!Number.isInteger(r)||r<1||r>100||t.some(e=>e.slot===r)||typeof i!=`string`||i.length>200||[...i].some(e=>e.charCodeAt(0)<32||e.charCodeAt(0)===127))return;let a;try{a=yv(e.deltas)}catch{return}if(!a||a.length%12!=0)return;let o=new DataView(a.buffer),s=Float32Array.from({length:a.length/4},(e,t)=>o.getFloat32(t*4,!0));if(!s.every(e=>Number.isFinite(e)&&Math.abs(e)<=1e9))return;t.push({slot:r,name:i,deltas:s})}return t.sort((e,t)=>e.slot-t.slot)}function xv(e,t){let n;try{n=yv(e)}catch{return}if(!t||!n||n.length!==12*t**3)return;let r=new DataView(n.buffer),i=Float32Array.from({length:n.length/4},(e,t)=>r.getFloat32(t*4,!0));return i.every(e=>Number.isFinite(e)&&Math.abs(e)<=1e6)?i:void 0}function Sv(e,t){let n=typeof e==`object`&&e&&!Array.isArray(e)?e:void 0,r=yv(n?.bones),i=yv(n?.amounts);if(!r||!i||r.length%8!=0||i.length!==r.length*2)return;let a=new DataView(r.buffer),o=new DataView(i.buffer),s={bones:Uint16Array.from({length:r.length/2},(e,t)=>a.getUint16(t*2,!0)),amounts:Float32Array.from({length:i.length/4},(e,t)=>o.getFloat32(t*4,!0))};if(!(!s.bones.every(e=>e<t)||!s.amounts.every(e=>Number.isFinite(e)&&e>=0&&e<=1.0001))){for(let e=0;e<s.amounts.length;e+=4){let t=s.amounts[e]+s.amounts[e+1]+s.amounts[e+2]+s.amounts[e+3];if(t>0)for(let n=e;n<e+4;n+=1)s.amounts[n]/=t}return s}}function Cv(e,t,n){if(e===void 0)return{};let r=typeof e==`object`&&e&&!Array.isArray(e)?e:void 0,i=e=>Array.isArray(e)&&e.length===16&&e.every(e=>typeof e==`number`&&Number.isFinite(e)&&Math.abs(e)<=1e9),a=r&&Array.isArray(r.bones)&&r.bones.length<=256?r.bones:void 0;if(!(r&&i(r.bind)&&typeof r.inner==`number`&&typeof r.outer==`number`&&r.inner>=0&&r.outer>=r.inner&&r.outer<=1e9&&a?.every(e=>typeof e==`object`&&!!e&&typeof e.node==`string`&&tv.test(e.node)&&e.node!==t&&i(e.bind))))throw new $(`The skin of ${n} is malformed.`);let o=r.weights===void 0?void 0:Sv(r.weights,Math.max(1,a.length));if(r.weights!==void 0&&!o)throw new $(`The skin weights of ${n} are malformed.`);return{skin:{bind:r.bind,inner:r.inner,outer:r.outer,bones:a.map(e=>({node:e.node,bind:e.bind})),...o&&a.length>0?{weights:o}:{}}}}var wv=new WeakMap;function Tv(e,t,n){if(e===void 0)return t;let r=Array.isArray(e)&&e.every(e=>Array.isArray(e)&&e.length===2&&e.every(e=>Number.isInteger(e)&&e>=1)&&e[0]<=65535)?e:void 0;if(!r)throw new $(`The material IDs of ${n} are malformed.`);let i=t.faceStarts.length-1;if(r.reduce((e,[,t])=>e+t,0)!==i)return t;let a=JSON.stringify(r),o=wv.get(t)?.get(a);if(o)return o;let s=new Uint32Array(i),c=0;for(let[e,t]of r)s.fill(e,c,c+t),c+=t;let l={...t,materialIds:s};return wv.set(t,(wv.get(t)??new Map).set(a,l)),l}function Ev(e,t,n){if(e===void 0)return{};if(!(Array.isArray(e)&&e.length<=64&&new Set(e).size===e.length&&e.every(e=>typeof e==`string`&&tv.test(e)&&e!==t)))throw new $(`The space warp bindings of ${n} are malformed.`);return{warps:e}}function Dv(e,t,n){if(e===void 0)return{};let r=e=>typeof e==`object`&&e&&!Array.isArray(e)?e:void 0,i=r(e),a=e=>typeof e==`number`&&Number.isFinite(e)&&Math.abs(e)<=36e3,o=i&&Array.isArray(i.joints)&&i.joints.length===3?i.joints.map(r):void 0;if(!(i&&typeof i.terminator==`boolean`&&o?.every(e=>e&&typeof e.active==`boolean`&&typeof e.limited==`boolean`&&a(e.from)&&a(e.to)&&e.from<=e.to)&&(i.follow===void 0||typeof i.follow==`string`&&tv.test(i.follow)&&i.follow!==t)))throw new $(`The IK settings of ${n} are malformed.`);let s=e=>({active:e.active,limited:e.limited,from:e.from,to:e.to});return{ik:{terminator:i.terminator,joints:[s(o[0]),s(o[1]),s(o[2])],...typeof i.follow==`string`?{follow:i.follow}:{}}}}function Ov(e,t){if(e===void 0)return{};let n=typeof e==`object`&&e&&!Array.isArray(e)?e:void 0;if(!n||typeof n.group!=`string`||!tv.test(n.group)||n.reference!==void 0&&typeof n.reference!=`boolean`)throw new $(`${t} names its instances in a malformed way.`);return{instance:{group:n.group,...n.reference?{reference:!0}:{}}}}function kv(e,t,n){if(e===void 0)return{};if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`The controllers of ${n} are malformed.`);let r={};for(let[i,a]of Object.entries(e)){let e=typeof a==`object`&&a&&!Array.isArray(a)?a:void 0;if(!gg.includes(i)||e?.kind!==_g[i])throw new $(`${n} has a controller this release does not know.`);if(typeof e.node!=`string`||!tv.test(e.node)||e.node===t)throw new $(`A controller of ${n} names an invalid object.`);let o=Av(bg[i],e.params,`A controller of ${n}`);r[i]={node:e.node,params:o.params,extraParams:o.extra,extra:Object.fromEntries(Object.entries(e).filter(([e])=>!pv.has(e)))}}return Object.keys(r).length?{motion:r}:{}}function Av(e,t,n){let r=t===void 0?{}:t;if(typeof r!=`object`||!r||Array.isArray(r))throw new $(`${n} has malformed parameters.`);try{return Zl(e,r)}catch(e){throw new $(`${n}: ${e instanceof Ul?e.message:`invalid parameters.`}`)}}function jv(e,t){if(e===void 0)return[];if(!Array.isArray(e)||e.length>64)throw new $(`Node ${t} has a malformed modifier stack.`);let n=e.map(e=>{if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`Node ${t} has a malformed modifier.`);let n=e;if(typeof n.id!=`string`||!tv.test(n.id))throw new $(`A modifier on ${t} has no valid id.`);if(!wf(n.kind))return{type:`foreign`,id:n.id,kind:String(n.kind??`unknown`),raw:n};if(n.enabled!==void 0&&typeof n.enabled!=`boolean`)throw new $(`A modifier on ${t} has an invalid enabled flag.`);let r=Av(Cf[n.kind].params,n.params,`${Cf[n.kind].label} on ${t}`),i=n.uvs===void 0?void 0:ev(n.uvs),a=n.uvs_topology,o=n.uvs_checksum,s=e=>e===void 0||Number.isInteger(e)&&e>=0&&e<=4294967295;if(n.uvs!==void 0&&!i||!s(a)||!s(o))throw new $(`The mapping coordinates of a modifier on ${t} are malformed.`);let c=a!==void 0&&(o===void 0||o===$_(i))?a:void 0,l=i&&Array.isArray(n.pins)&&n.pins.length>0&&n.pins.every(e=>Number.isInteger(e)&&e>=0&&e<i.length/2)?[...new Set(n.pins)].sort((e,t)=>e-t):void 0,u=n.kind===`morph`,d=xf[n.kind]!==void 0,f=n.channels===void 0||!u?void 0:bv(n.channels);if(n.channels!==void 0&&u&&!f)throw new $(`The Morph channels of a modifier on ${t} are malformed.`);let p=n.lattice===void 0||!d?void 0:xv(n.lattice,xf[n.kind]);if(n.lattice!==void 0&&d&&!p)throw new $(`The FFD control points of a modifier on ${t} are malformed.`);let m;try{m=n.map===void 0||n.kind!==`displace`?void 0:N_(n.map,`The Displace map on ${t}`)}catch(e){throw new $(e instanceof A_?e.message:`The Displace map on ${t} is malformed.`)}return{...f?.length?{channels:f}:{},...p?{lattice:p}:{},...m?{map:m}:{},...i?{uvs:i,...c===void 0?{}:{uvsTopology:c},...l?{pins:l}:{}}:{},type:`modifier`,id:n.id,kind:n.kind,enabled:n.enabled!==!1,params:r.params,extraParams:r.extra,extra:Object.fromEntries(Object.entries(n).filter(([e])=>!hv.has(e)||e===`map`&&!m||e===`channels`&&!u||e===`lattice`&&!d))}});if(new Set(n.map(e=>e.id)).size!==n.length)throw new $(`Two modifiers on ${t} share an id.`);return n}function Mv(e,t){if(!Array.isArray(e)||e.length>cv)throw new $(`The splines of ${t} are malformed.`);let n=0,r=e=>{if(!Array.isArray(e)||e.length!==3||!e.every(e=>typeof e==`number`&&Number.isFinite(e)&&Math.abs(e)<=1e9))throw new $(`A knot of ${t} has an invalid point or handle.`);return[e[0],e[1],e[2]]},i=e=>{let n=Array.isArray(e)?e[0]:void 0;if(!wu.includes(n))throw new $(`A knot of ${t} is malformed.`);let i=n===`bezier`||n===`bezier_corner`,a=e;if(a.length!==(i?4:2))throw new $(`A knot of ${t} is malformed.`);return i?Fu(n,r(a[1]),r(a[2]),r(a[3])):Fu(n,r(a[1]))};return{splines:e.map(e=>{let r=typeof e==`object`&&e&&!Array.isArray(e)?e:void 0;if(!r||typeof r.closed!=`boolean`||!Array.isArray(r.knots)||r.knots.length<2)throw new $(`A spline of ${t} is malformed.`);if(n+=r.knots.length,n>1e6)throw new $(`${t} has more than ${$g.toLocaleString(`en-US`)} knots.`);return{closed:r.closed,knots:r.knots.map(i)}})}}function Nv(e,t){if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`The path of ${t} is malformed.`);let n=e;if(n.node!==void 0&&(typeof n.node!=`string`||!tv.test(n.node)))throw new $(`The path of ${t} names an invalid object.`);return{...typeof n.node==`string`?{node:n.node}:{},shape:Mv(n.splines,t)}}function Pv(e,t){if(!Array.isArray(e)||e.length>1e3)throw new $(`The shapes of ${t} are malformed.`);return e.map(e=>{let n=typeof e==`object`&&e?e.at:void 0;if(typeof n!=`number`||!(n>=0&&n<=100))throw new $(`A shape of ${t} stands outside its path.`);return{at:n,...Nv(e,t)}})}function Fv(e,t){if(e===void 0)return{};if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`The deformations of ${t} are malformed.`);let n={};for(let r of[`scale`,`twist`]){let i=e[r];if(i===void 0)continue;let a=typeof i==`object`&&i&&!Array.isArray(i)?i:void 0,o=a?.points;if(!(a&&typeof a.on==`boolean`&&Array.isArray(o)&&o.length>=2&&o.length<=1e3&&o.every((e,t)=>Array.isArray(e)&&e.length===2&&e.every(e=>typeof e==`number`&&Number.isFinite(e))&&e[0]>=0&&e[0]<=100&&Math.abs(e[1])<=1e6&&(t===0||e[0]>=o[t-1][0]))))throw new $(`The ${r} deformation of ${t} is malformed.`);n[r]={on:a.on,points:o.map(([e,t])=>[e,t])}}return n}function Iv(e,t){let n=typeof e==`object`&&e&&!Array.isArray(e)?e:{};if(typeof n.name!=`string`||C_(n.name)!==n.name||typeof n.sha256!=`string`||!/^[0-9a-f]{64}$/.test(n.sha256))throw new $(`The light profile of ${t} is named in a malformed way.`);return{name:n.name,sha256:n.sha256}}function Lv(e){try{return Rv(e.raw.transform,e.name)}catch{return Jg}}function Rv(e,t,n=`transform`){if(e===void 0)return Jg;if(typeof e!=`object`||!e||Array.isArray(e))throw new $(`Node ${t} has a malformed ${n}.`);let r=e,i=(e,i,a)=>{let o=r[e];if(o===void 0)return i;if(!Array.isArray(o)||o.length!==3||!o.every(e=>typeof e==`number`&&Number.isFinite(e)&&a(e)))throw new $(`Node ${t} has an invalid ${n===`transform`?e:`${n} ${e}`}.`);return[o[0],o[1],o[2]]};return{position:i(`position`,Jg.position,e=>Math.abs(e)<=n_),rotation:i(`rotation`,Jg.rotation,e=>Math.abs(e)<=1e6),scale:i(`scale`,Jg.scale,e=>Math.abs(e)>=r_.min&&Math.abs(e)<=r_.max)}}var zv=Math.PI/180,Bv=new Yt,Vv=new _t,Hv=new V,Uv=new V;function Wv(e,t=new _t){return t.setFromEuler(Bv.set(e[0]*zv,e[1]*zv,e[2]*zv,`ZYX`))}function Gv(e){return Bv.setFromQuaternion(e,`ZYX`),[i_(Bv.x/zv),i_(Bv.y/zv),i_(Bv.z/zv)]}function Kv(e,t){let[n,r,i]=Gv(e),a=e=>e.map((e,n)=>i_(e+360*Math.round((t[n]-e)/360))),o=e=>e.reduce((e,n,r)=>e+Math.abs(n-t[r]),0),s=a([n,r,i]),c=a([n+180,180-r,i+180]);return o(c)<o(s)?c:s}function qv(e,t=new U){return t.compose(Hv.set(...e.position),Wv(e.rotation,Vv),Uv.set(...e.scale))}function Jv(e,t){let n=new V,r=new _t,i=new V;return e.decompose(n,r,i),{position:[a_(n.x),a_(n.y),a_(n.z)],rotation:t?Kv(r,t):Gv(r),scale:[i_(o_(i.x)),i_(o_(i.y)),i_(o_(i.z))]}}var Yv=new Map,Xv=256*1024*1024,Zv=0,Qv=new Map,$v=`A modifier from a newer release; it is kept in the file but not applied.`,ey={positions:new Float32Array,faceStarts:new Uint32Array(1),faceVertices:new Uint32Array,smoothing:new Uint32Array},ty=e=>e.type===`mesh`?e.mesh:e.type===`primitive`?Xf(e.kind,e.params):e.type===`loft`?ay(e).mesh:e.type===`boolean`?ry(e).mesh:e.type===`particles`?ey:vd(cy(e).lines),ny=new WeakMap;function ry(e){let t=ny.get(e.operands);t||(t=new WeakMap,ny.set(e.operands,t));let n=t.get(e.params);if(n)return n;let r=e=>{let t=qv(e.transform);return e.offset&&t.multiply(qv(e.offset)),{mesh:py(e).mesh,matrix:t.elements}},i=yp([r(e.operands[0]),r(e.operands[1])],eu(e.params,`operation`)),a={mesh:i.mesh??ey,...i.note?{note:i.note}:{}};return t.set(e.params,a),a}var iy=new WeakMap;function ay(e){let t=iy.get(e.path);if(t&&t.node.sections===e.sections&&t.node.deformations===e.deformations&&t.node.params===e.params)return t.result;let n=Kp(e.path.shape,e.sections,Vp(e.params,e.deformations));return iy.set(e.path,{node:e,result:n}),n}var oy=new WeakMap;function sy(e,t){let n=oy.get(e);return n?.params!==t&&(n={params:t,lines:Ju(e,nh(t))},oy.set(e,n)),{shape:e,lines:n.lines}}function cy(e){return sy(e.type===`shape`?ih(e.kind,e.params):e.shape,e.params)}var ly=new WeakMap;function uy(e,t){let n=ly.get(e);return n||(n=xu(e,t&&t.type===`primitive`?Yf(t.kind):vu),ly.set(e,n)),n}function dy(e,t,n,r,i){if(`shape`in t){if(!e.shape){let r=e.apply(vd(t.lines),n,i);return{value:{mesh:r.mesh},note:r.note}}let a=e.shape(t,n,i);return{value:`shape`in a?sy(a.shape,r):{mesh:a.mesh},note:a.note}}let a=e.apply(t.mesh,n,i);return{value:{mesh:a.mesh},note:a.note}}var fy=e=>e.type===`shape`||e.type===`spline`?cy(e):{mesh:uy(ty(e),e)};function py(e){let t=fy(e),n=e.type===`mesh`?e.mesh:e.type===`spline`?e.shape:e.type===`loft`||e.type===`boolean`?ty(e):e.params,r=e.type===`loft`?ay(e).note:e.type===`boolean`?ry(e).note:void 0,i=e.type===`spline`?e.params:void 0;if(e.modifiers.length===0)return my(t,Qv,[],r);let a=Yv.get(e.id),o=0;if(a&&a.base===n&&a.params===i)for(;o<e.modifiers.length&&o<a.entries.length&&a.entries[o]===e.modifiers[o];)o+=1;let s=a?a.values.slice(0,o):[],c=a?a.notes.slice(0,o):[],l=o>0?s[o-1]:t;for(let t=o;t<e.modifiers.length;t+=1){let n=e.modifiers[t],r;if(n.type===`foreign`)r=$v;else if(n.enabled&&n.kind===`unwrap`){let e=Q_(hy(l),n.uvs,n.uvsTopology);l={mesh:e.mesh},r=e.note}else if(n.enabled&&n.kind===`morph`){let e=iu(`shape`in l?vd(l.lines):l.mesh,n.channels,n.params);l={mesh:e.mesh},r=e.note}else n.enabled&&({value:l,note:r}=dy(Cf[n.kind],l,n.params,`params`in e?e.params:{},n));s.push(l),c.push(r)}yy(e.id,{base:n,params:i,entries:e.modifiers,values:s,notes:c,bytes:by(t,s)});let u=new Map;return e.modifiers.forEach((e,t)=>{c[t]&&u.set(e.id,c[t])}),my(l,u,s.map(e=>`shape`in e),r)}function my(e,t,n,r){let i=r?{baseNote:r}:{};return`shape`in e?{mesh:ey,shape:e,notes:t,shapes:n,...i}:{mesh:e.mesh.uvs?e.mesh:uy(e.mesh),notes:t,shapes:n,...i}}var hy=e=>{let t=`shape`in e?vd(e.lines):e.mesh;return t.uvs?t:uy(t)},gy=new WeakMap;function _y(e){let t=py(e);if(!t.shape)return cu(t.mesh)>0?t.mesh:void 0;if(e.type!==`shape`&&e.type!==`spline`||!Q(e.params,`renderable`))return;let{lines:n}=t.shape,r=gy.get(n);return r?.params!==e.params&&(r={params:e.params,mesh:uy(Ed(n,Z(e.params,`thickness`),Z(e.params,`sides`),Z(e.params,`angle`)))},gy.set(n,r)),cu(r.mesh)>0?r.mesh:void 0}function vy(e){let t=py(e);return t.shape?Yu(t.shape.lines):lu(t.mesh)>0?mu(t.mesh):void 0}function yy(e,t){let n=Yv.get(e);n&&(Yv.delete(e),Zv-=n.bytes),Yv.set(e,t),Zv+=t.bytes;for(let[t,n]of Yv){if(Zv<=Xv||t===e)break;Yv.delete(t),Zv-=n.bytes}}function by(e,t){let n=0,r=e;for(let e of t){if(e!==r)if(`shape`in e)n+=e.lines.reduce((e,t)=>e+t.points.byteLength,0);else{let t=`mesh`in r?r.mesh:void 0;e.mesh.positions!==t?.positions&&(n+=e.mesh.positions.byteLength),e.mesh.faceVertices!==t?.faceVertices&&(n+=e.mesh.faceVertices.byteLength+e.mesh.faceStarts.byteLength+e.mesh.smoothing.byteLength)}r=e}return n}var xy=e=>e.type===`foreign`||!e.motion?[]:gg.flatMap(t=>e.motion[t]?[e.motion[t].node]:[]),Sy=new WeakMap;function Cy(e){if(!e||!t_(e))return;let t=py(e).shape?.shape;if(!t)return;let n=nh(e.params),r=`${n.steps}/${n.optimize}/${n.adaptive}`,i=Sy.get(t);if(i?.key===r)return i.line;let a=jp(t,n);return Sy.set(t,{key:r,line:a}),a}var wy=(e,t)=>e.closed?t/100-Math.floor(t/100):Math.min(1,Math.max(0,t/100));function Ty(e,t,n,r){let i=new V,a=new _t,o=new V;t.decompose(i,a,o);let s=e.motion?.position,c=s&&Cy(n(s.node)),l=c&&r(s.node);if(s&&c&&l){let e=wy(c,Z(s.params,`percent`)),t=Q(s.params,`constant_velocity`);if(i.set(...Fp(c,e,t)).applyMatrix4(l.geometry),Q(s.params,`follow`)){let n=Rp(c,e,t),r=new V(...n.tangent).transformDirection(l.geometry);if(Ey(a,r,new V(...n.binormal).transformDirection(l.geometry),s.params),Q(s.params,`bank`)){let n=Math.max(1e-4,Z(s.params,`smoothness`)*c.length/20),i=l.geometry.determinant()<0?-1:1,o=-Math.atan(i*Z(s.params,`bank_amount`)*zp(c,e,t,n)*c.length/(2*Math.PI));a.premultiply(new _t().setFromAxisAngle(r,o))}}}let u=e.motion?.rotation,d=u&&r(u.node);if(u&&d){let e=new V().setFromMatrixPosition(d.world).sub(i);e.lengthSq()>1e-18&&(e.normalize(),Ey(a,e,new V(0,0,1),u.params),a.premultiply(new _t().setFromAxisAngle(e,Z(u.params,`roll`)*Math.PI/180)))}return new U().compose(i,a,o)}function Ey(e,t,n,r){let i=t.clone().multiplyScalar(Q(r,`flip`)?-1:1),a=n.clone().addScaledVector(t,-n.dot(t));a.lengthSq()<1e-12&&a.set(0,1,0).addScaledVector(t,-t.y),a.normalize();let o=new V,s=new V,c=new V,l=eu(r,`axis`);l===`z`?(c.copy(i),s.copy(a),o.crossVectors(s,c)):l===`y`?(s.copy(i),c.copy(a),o.crossVectors(s,c)):(o.copy(i),c.copy(a),s.crossVectors(c,o)),e.setFromRotationMatrix(new U().makeBasis(o,s,c))}var Dy=1e3,Oy=e=>e.type===`foreign`?typeof e.raw.parent==`string`?e.raw.parent:void 0:e.parent,ky=new WeakMap;function Ay(e){if(e.type!==`foreign`)return e.transform;let t=ky.get(e);return t||(t=Lv(e),ky.set(e,t)),t}var jy=e=>e_(e)?e.offset:void 0;function My(e){let t=new Map(e.map(e=>[e.id,e])),n=new Map;for(let r of e){let e=[],i=new Set,a=r;for(;a&&!n.has(a.id);){if(i.has(a.id))return`${a.name} is linked to itself through its parents.`;i.add(a.id),e.push(a);let n=Oy(a);if(n===void 0){a=void 0;break}let r=t.get(n);if(!r)return`${a.name} is linked to an object that is missing from the scene.`;a=r}let o=a?n.get(a.id):-1;for(let t=e.length-1;t>=0;--t){if(o+=1,o>=1e3)return`The links nest more than ${Dy} deep.`;n.set(e[t].id,o)}}}var Ny=new WeakMap;function Py(e){let t=Ny.get(e.nodes);if(!t){let n=new Map(e.nodes.map(e=>[e.id,e])),r=new Map;for(let t of e.nodes){let e=Oy(t);if(e===void 0||!n.has(e))continue;let i=r.get(e);i?i.push(t.id):r.set(e,[t.id])}t={byId:n,children:r},Ny.set(e.nodes,t)}return t}var Fy=(e,t)=>Py(e).byId.get(t),Iy=(e,t)=>Py(e).children.get(t)??[];function Ly(e){let t=Oy(e);return t===void 0?xy(e):[t,...xy(e)]}function Ry(e){if(!e.some(e=>xy(e).length>0))return;let t=new Map(e.map(e=>[e.id,e]));for(let n of e)if(xy(n).some(e=>!t.has(e)))return`${n.name} follows or looks at an object that is missing from the scene.`;let n=new Map,r=new Set;for(let i of e){if(n.has(i.id))continue;let e=[{node:i,next:0,needs:Ly(i).filter(e=>t.has(e))}];for(r.add(i.id);e.length>0;){let i=e.at(-1);if(i.next<i.needs.length){let a=i.needs[i.next++];if(r.has(a))return`${t.get(a).name} stands by itself through its links and controllers.`;if(n.has(a))continue;let o=t.get(a);r.add(a),e.push({node:o,next:0,needs:Ly(o).filter(e=>t.has(e))});continue}e.pop(),r.delete(i.node.id);let a=i.needs.reduce((e,t)=>Math.max(e,n.get(t)+1),0);if(a>=1e3)return`The links and controllers nest more than ${Dy} deep.`;n.set(i.node.id,a)}}}var zy=new WeakMap,By=new Map,Vy={world:new U,geometry:new U};function Hy(e,t,n=0){let r=zy.get(e.nodes);r||(r=new Map,zy.set(e.nodes,r));let i=r.get(t);if(i)return i;let a=Fy(e,t);if(!a)return Vy;let o=t=>n<1e3&&Fy(e,t)?Hy(e,t,n+1):void 0,s=Oy(a),c=s===void 0?void 0:o(s)?.world,l=Ay(a),u=jy(a),d=a.type===`foreign`?void 0:a.motion,f=d?[d,...xy(a).flatMap(t=>[Fy(e,t),o(t)])]:[],p=By.get(t),m;if(p&&p.transform===l&&p.offset===u&&p.parent===c&&p.sources.length===f.length&&p.sources.every((e,t)=>e===f[t]))m=p.placement;else{let n=qv(l),r=c?c.clone().multiply(n):n,i=d?Ty(a,r,t=>Fy(e,t),o):r;m={world:i,geometry:u?i.clone().multiply(qv(u)):i},By.set(t,{transform:l,offset:u,parent:c,sources:f,placement:m})}return r.set(t,m),m}var Uy=(e,t)=>Hy(e,t).world,Wy=(e,t)=>Hy(e,t).geometry;function Gy(e,t){let n=Oy(t);return n!==void 0&&Fy(e,n)?Uy(e,n):void 0}var Ky=new WeakMap,qy=rg.find(e=>e.key===`target_distance`);function Jy(e,t){if(Gy(e,t)===void 0&&!t.motion)return t;let n=Uy(e,t.id),r=t.type===`camera`?t.motion?.rotation?.node:void 0,i=r!==void 0&&Fy(e,r)?Uy(e,r):void 0,a=Ky.get(t);if(a?.world===n&&a.target===i)return a.node;let o=i&&new V().setFromMatrixPosition(i).distanceTo(new V().setFromMatrixPosition(n)),s={...t,transform:Jv(n,t.transform.rotation),...o&&`params`in t?{params:{...t.params,target_distance:Xl(qy,o)}}:{}};return Ky.set(t,{world:n,target:i,node:s}),s}var Yy=[`generic`,`millimeters`,`centimeters`,`meters`,`inches`,`feet`],Xy={generic:.0254,millimeters:.001,centimeters:.01,meters:1,inches:.0254,feet:.3048},Zy={min:.001,max:1e5},Qy={min:1,max:100},$y=new Set([`format`,`version`,`name`,`units`,`grid`,`nodes`,`materials`,`environment`,`render`,`time`,`selection_sets`]),eb=/^#[0-9a-f]{6}$/i,tb={zenith:3829172,horizon:13030626,ground:7235164,light:100},nb=[`zenith`,`horizon`,`ground`],rb={min:0,max:1e3},ib=[`linear`,`exponential`],ab={type:`linear`,color:12106946,near:100,far:1e3},ob={min:0,max:1e7},sb={min:-360,max:360},cb={min:0,max:1e6},lb={background:0,ambient:0,extra:{}},ub=[`none`,`neutral`,`agx`,`filmic`],db=[`single`,`segment`,`range`],fb=[`scanline`,`path_tracer`],pb={width:640,height:480,shadows:!0,antialias:!0,transparent:!1,toneMapping:`none`,exposure:0,physicalCamera:!1,ev:15,occlusion:!0,occlusionStrength:100,shadowQuality:1,renderer:`scanline`,samples:1024,timeLimit:0,bounces:8,noiseThreshold:.02,glare:0,denoise:!0,depthOfField:!1,fStop:2.8,timeOutput:`single`,rangeStart:0,rangeEnd:100,everyNth:1,extra:{}},mb={min:16,max:4096},hb={min:-10,max:10},gb={min:-6,max:24},_b=e=>2**e.exposure/(e.physicalCamera?1.2*2**e.ev:1),vb={min:.001,max:1e7},yb={min:0,max:100},bb=[.5,1,2,4],xb={min:1,max:1e3},Sb={min:1,max:65536},Cb={min:0,max:86400},wb={min:1,max:32},Tb={min:.5,max:64},Eb={min:0,max:1},Db={min:0,max:100},Ob=`width.height.shadows.antialias.transparent.tone_mapping.exposure.physical_camera.ev.ambient_occlusion.ao_radius.ao_strength.shadow_quality.renderer.samples.time_limit.bounces.noise_threshold.glare.denoise.depth_of_field.f_stop.time_output.range_start.range_end.every_nth`.split(`.`),kb=class extends Error{};function Ab(e,t=new Map,n=new Map){let r=Hb(e,`The scene document`);if(r.format!==`shumbark.scene`)throw new kb(`The file does not contain a Shumbark scene.`);if(!Number.isSafeInteger(r.version)||r.version<1)throw new kb(`The scene version is malformed.`);if(r.version>3)throw new kb(`The scene was written by a newer release (scene version ${String(r.version)}).`);let i=Hb(r.grid,`The grid settings`);if(!Array.isArray(r.nodes)||r.nodes.length>1e5)throw new kb(`The scene's node list is malformed.`);let a;try{a=r.nodes.map(e=>Fb(gv(e,t),n))}catch(e){throw new kb(e instanceof $?e.message:`A scene node is malformed.`)}if(new Set(a.map(e=>e.id)).size!==a.length)throw new kb(`Two scene nodes share an id.`);let o=My(a)??Ry(a);if(o)throw new kb(o);let s=Mb(r.materials,n),c=new Set(s.map(e=>e.id));for(let e of a)if(e_(e)&&e.material!==void 0&&!c.has(e.material))throw new kb(`The material of ${e.name} is missing from the scene.`);let l=Object.fromEntries(Object.entries(r).filter(([e])=>!$y.has(e))),u={name:r.name,units:r.units,grid:{spacing:i.spacing,majorEvery:i.major_every},nodes:a,materials:s,environment:Pb(r.environment,n),render:zb(r.render),time:Nb(r.time),selectionSets:jb(r.selection_sets),extra:l};return Vb(u),u}function jb(e){if(e===void 0)return[];if(!Array.isArray(e)||e.length>1e3)throw new kb(`The named selection sets are malformed.`);let t=e.map(e=>{let t=typeof e==`object`&&e&&!Array.isArray(e)?e:void 0;if(!t||typeof t.name!=`string`||!s_(t.name)||!Array.isArray(t.nodes)||t.nodes.length>1e5||!t.nodes.every(e=>typeof e==`string`&&e.length>0&&e.length<=40))throw new kb(`A named selection set is malformed.`);return{name:t.name,nodes:t.nodes}});if(new Set(t.map(e=>e.name)).size!==t.length)throw new kb(`Two named selection sets share a name.`);return t}function Mb(e,t){if(e===void 0)return[];if(!Array.isArray(e)||e.length>1e4)throw new kb(`The scene's material library is malformed.`);let n;try{n=e.map(e=>W_(e,t))}catch(e){throw new kb(e instanceof V_?e.message:`A material is malformed.`)}if(new Set(n.map(e=>e.id)).size!==n.length)throw new kb(`Two materials share an id.`);return n}function Nb(e){try{return qg(e)}catch(e){throw new kb(e instanceof Rg?e.message:`The time settings are malformed.`)}}function Pb(e,t){if(e===void 0)return lb;let n=Hb(e,`The environment`),r=(e,t,n,r)=>{let i=e[t];if(i===void 0)return n;if(typeof i!=`string`||!eb.test(i))throw new kb(`The ${r} colour is invalid.`);return Number.parseInt(i.slice(1),16)},i={background:r(n,`background`,lb.background,`environment's background`),ambient:r(n,`ambient`,lb.ambient,`environment's ambient`),extra:Bb(n,[`background`,`ambient`,`sky`,`fog`,`hdri`])},a=n.sky===void 0?void 0:Hb(n.sky,`The sky`),o=n.fog===void 0?void 0:Hb(n.fog,`The fog`),s=n.hdri===void 0?void 0:Hb(n.hdri,`The HDRI`);return{...i,...a?{sky:{...Object.fromEntries(nb.map(e=>[e,r(a,e,tb[e],`sky's ${e}`)])),light:Rb(a,`light`,tb.light,rb,`The sky's light`)}}:{},...o?{fog:Lb(o,(e,t)=>r(o,e,t,`fog's`))}:{},...s?{hdri:Ib(s,t)}:{}}}function Fb(e,t){let n=e.type===`light`&&e.profile?t.get(e.profile.sha256):void 0;return n&&e.type===`light`?{...e,profile:{...e.profile,bytes:n}}:e}function Ib(e,t){let n=Hb(e.image,`The HDRI's picture`);if(typeof n.name!=`string`||C_(n.name)!==n.name||typeof n.sha256!=`string`||!/^[0-9a-f]{64}$/.test(n.sha256))throw new kb(`The HDRI's picture is named in a malformed way.`);let r=t.get(n.sha256);return{image:{name:n.name,sha256:n.sha256,...r?{bytes:r}:{}},rotation:Rb(e,`rotation`,0,sb,`The HDRI's rotation`),strength:Rb(e,`strength`,1,cb,`The HDRI's strength`)}}function Lb(e,t){let n=e.type??ab.type;if(!ib.includes(n))throw new kb(`The fog's type is not one this release knows.`);let r=Rb(e,`near`,ab.near,ob,`The fog's near distance`),i=Rb(e,`far`,ab.far,ob,`The fog's far distance`);if(i<=r)throw new kb(`The fog must end farther away than it starts.`);return{type:n,color:t(`color`,ab.color),near:r,far:i}}function Rb(e,t,n,r,i){let a=e[t]??n;if(typeof a!=`number`||!Number.isFinite(a)||a<r.min||a>r.max)throw new kb(`${i} must be from ${r.min} to ${r.max}.`);return a}function zb(e){if(e===void 0)return pb;let t=Hb(e,`The render settings`),n=e=>{let n=t[e]??pb[e];if(!Number.isSafeInteger(n)||n<mb.min||n>mb.max)throw new kb(`The render ${e} must be a whole number of pixels from ${mb.min} to ${mb.max}.`);return n},r=(e,n)=>{let r=t[e]??n;if(typeof r!=`boolean`)throw new kb(`The render setting ${e} must be true or false.`);return r},i=t.tone_mapping??pb.toneMapping;if(!ub.includes(i))throw new kb(`The render's tone mapping is not one this release knows.`);let a=t.ao_radius===void 0?void 0:Rb(t,`ao_radius`,1,vb,`The ambient occlusion radius`),o=t.shadow_quality??pb.shadowQuality;if(!bb.includes(o))throw new kb(`The render's shadow quality must be one of ${bb.join(`, `)}.`);let s=t.renderer??pb.renderer;if(!fb.includes(s))throw new kb(`The render's renderer is not one this release knows.`);let c=(e,n,r,i)=>{let a=t[e]??n;if(!Number.isSafeInteger(a)||a<r.min||a>r.max)throw new kb(`${i} must be a whole number from ${r.min} to ${r.max}.`);return a},l=t.time_output??pb.timeOutput;if(!db.includes(l))throw new kb(`The render's time output is not one this release knows.`);let u=(e,n)=>{let r=t[e]??n;if(!Number.isSafeInteger(r)||Math.abs(r)>1e6)throw new kb(`The render's ${e.replace(`_`,` `)} must be a whole frame.`);return r},d=u(`range_start`,pb.rangeStart),f=u(`range_end`,pb.rangeEnd);if(f<d)throw new kb(`The render's range must not end before it starts.`);let p=t.every_nth??pb.everyNth;if(!Number.isSafeInteger(p)||p<xb.min||p>xb.max)throw new kb(`The render's every Nth frame must be a whole number from ${xb.min} to ${xb.max}.`);return{width:n(`width`),height:n(`height`),shadows:r(`shadows`,pb.shadows),antialias:r(`antialias`,pb.antialias),transparent:r(`transparent`,pb.transparent),toneMapping:i,exposure:Rb(t,`exposure`,pb.exposure,hb,`The render's exposure`),physicalCamera:r(`physical_camera`,pb.physicalCamera),ev:Rb(t,`ev`,pb.ev,gb,`The camera's EV`),occlusion:r(`ambient_occlusion`,pb.occlusion),...a===void 0?{}:{occlusionRadius:a},occlusionStrength:Rb(t,`ao_strength`,pb.occlusionStrength,yb,`The ambient occlusion strength`),shadowQuality:o,renderer:s,samples:c(`samples`,pb.samples,Sb,`The Path Tracer's samples`),timeLimit:Rb(t,`time_limit`,pb.timeLimit,Cb,`The Path Tracer's time limit`),bounces:c(`bounces`,pb.bounces,wb,`The Path Tracer's bounces`),noiseThreshold:Rb(t,`noise_threshold`,0,Eb,`The Path Tracer's noise threshold`),glare:Rb(t,`glare`,0,Db,`The render's glare`),denoise:r(`denoise`,pb.denoise),depthOfField:r(`depth_of_field`,pb.depthOfField),fStop:Rb(t,`f_stop`,pb.fStop,Tb,`The depth of field's f-stop`),timeOutput:l,rangeStart:d,rangeEnd:f,everyNth:p,extra:Bb(t,Ob)}}function Bb(e,t){return Object.fromEntries(Object.entries(e).filter(([e])=>!t.includes(e)))}function Vb(e){let t=e.name;if(typeof t!=`string`||t.trim()===``||t.length>120||/[\u0000-\u001f\u007f]/.test(t))throw new kb(`The scene name must be 1 to 120 printable characters.`);if(!Yy.includes(e.units))throw new kb(`The scene units are not supported.`);let{spacing:n,majorEvery:r}=e.grid;if(typeof n!=`number`||!Number.isFinite(n)||n<Zy.min||n>Zy.max)throw new kb(`The grid spacing must be between ${Zy.min} and ${Zy.max}.`);if(!Number.isSafeInteger(r)||r<Qy.min||r>Qy.max)throw new kb(`Major grid lines must repeat every ${Qy.min} to ${Qy.max} lines.`)}function Hb(e,t){if(typeof e!=`object`||!e||Array.isArray(e))throw new kb(`${t} is malformed.`);return e}var Ub=/^[A-Z0-9]{4}$/,Wb=class extends Error{},Gb=e=>(8-e%8)%8;async function Kb(e){if(e.size<32)throw new Wb(`This is not a Shumbark scene file (it is too short).`);let t=new Uint8Array(await e.slice(0,32).arrayBuffer()),n=new DataView(t.buffer);if(new TextDecoder().decode(t.subarray(0,8))!==`SHUMBARK`)throw new Wb(`This is not a Shumbark scene file.`);let r=n.getUint16(8,!0),i=n.getUint16(10,!0);if(r!==1)throw new Wb(`This file uses scene format ${r}, which this release cannot read.`);if(n.getUint32(12,!0)!==0)throw new Wb(`This file uses header features this release cannot read.`);let a=n.getUint32(16,!0);if(a>4096)throw new Wb(`This file declares too many chunks.`);let o=[],s=32;for(let t=0;t<a;t+=1){if(s+56>e.size)throw new Wb(`The file ends inside a chunk header.`);let t=new Uint8Array(await e.slice(s,s+56).arrayBuffer()),n=new DataView(t.buffer),r=String.fromCharCode(...t.subarray(0,4));if(!Ub.test(r))throw new Wb(`The file contains a malformed chunk id.`);let i=n.getUint32(4,!0),a=Jb(n.getBigUint64(8,!0)),c=Jb(n.getBigUint64(16,!0)),l=s+56,u=l+a;if(u>e.size)throw new Wb(`The file ends inside chunk ${r}.`);o.push({id:r,flags:i,rawLength:c,sha256:t.slice(24,56),stored:e.slice(l,u)}),s=u+Gb(a)}if(s!==e.size)throw new Wb(`The file has unexpected data after its last chunk.`);return{major:r,minor:i,chunks:o}}function qb(e){return(e.flags&-8)!=0}function Jb(e){if(e>BigInt(2**53-1))throw new Wb(`The file declares an impossible chunk length.`);return Number(e)}var Yb=1024*1024*1024,Xb=64,Zb=new Uint8Array(new Uint16Array([1]).buffer)[0]===1,Qb=class extends Error{},$b=e=>e+3&-4;function ex(e,t){let n=e.byteOffset%4==0?e:e.slice(),r=new DataView(n.buffer,n.byteOffset,n.byteLength),i=0,a=e=>{if(i+e>n.byteLength)throw new Qb(`Mesh data ends early.`)},o=e=>{a(e*4);let t=i,o=Zb?new Float32Array(n.buffer,n.byteOffset+t,e):Float32Array.from({length:e},(e,n)=>r.getFloat32(t+n*4,!0));return i+=e*4,o},s=e=>{a(e*4);let t=i,o=Zb?new Uint32Array(n.buffer,n.byteOffset+t,e):Uint32Array.from({length:e},(e,n)=>r.getUint32(t+n*4,!0));return i+=e*4,o};for(;i<n.byteLength;){a(4);let e=r.getUint32(i,!0);if(e===0||e>Xb)throw new Qb(`A mesh record has an invalid key.`);a(4+$b(e));let c=new TextDecoder(`utf-8`,{fatal:!0}).decode(n.subarray(i+4,i+4+e));i+=4+$b(e),a(16);let l=r.getUint32(i,!0),u=r.getUint32(i+4,!0),d=r.getUint32(i+8,!0);if(i+=16,l>16e6||d>64e6||u*3>d)throw new Qb(`The mesh ${c} is larger than this release can open.`);let f={positions:o(l*3),faceStarts:s(u+1),faceVertices:s(d),smoothing:s(u)};if(tx(f,c),t.has(c))throw new Qb(`Two meshes in the file share a key.`);t.set(c,f)}}function tx(e,t){let n=e.positions.length/3,r=e.faceStarts.length-1;if(e.faceStarts[0]!==0||e.faceStarts[r]!==e.faceVertices.length)throw new Qb(`The faces of mesh ${t} are malformed.`);for(let n=0;n<r;n+=1)if(e.faceStarts[n+1]-e.faceStarts[n]<3)throw new Qb(`Mesh ${t} has a face with fewer than three corners.`);for(let r of e.faceVertices)if(r>=n)throw new Qb(`Mesh ${t} refers to a vertex it does not have.`);for(let n of e.positions)if(!Number.isFinite(n)||Math.abs(n)>1e9)throw new Qb(`Mesh ${t} has a coordinate out of range.`)}var nx=`SCNE`,rx=64*1024*1024,ix=class extends Error{};async function ax(e,t){try{let n=await Kb(e),r=n.chunks.filter(e=>e.id===nx);if(r.length!==1)throw new ix(`The file must contain exactly one scene.`);let i=[],a=new Map,o=new Map,s=0;for(let e of n.chunks)if(e.id!==`SCNE`){if(e.id===`MESH`&&!qb(e)){ex(await ox(e,t,Yb),a);continue}if(e.id===`IMAG`&&!qb(e)){o.set(S_(e.sha256),await ox(e,t,__));continue}if(!(e.flags&2))throw new ix(`The file needs a newer release of Shumbark Studio 3D (it contains ${e.id} data).`);e.flags&4?i.push(e):s+=1}let c=r[0];if(qb(c))throw new ix(`The scene uses storage features this release cannot read.`);let l=await ox(c,t,rx),u;try{u=JSON.parse(new TextDecoder(`utf-8`,{fatal:!0}).decode(l))}catch{throw new ix(`The scene data is not valid text.`)}return{scene:Ab(u,a,o),preserved:i,dropped:s}}catch(e){throw e instanceof ix?e:e instanceof Wb||e instanceof f_||e instanceof kb||e instanceof Qb||e instanceof $?new ix(e.message):new ix(`The file could not be read${e instanceof Error&&e.message?`: ${e.message}`:`.`}`)}}async function ox(e,t,n){let r=new Uint8Array(await e.stored.arrayBuffer());return t.run(`payload.decode`,{stored:r,flags:e.flags,rawLength:e.rawLength,sha256:e.sha256.slice(),maxRawLength:n})}var sx=new WeakMap;function cx(e,t){let n=Iy(e,t.id).map(t=>Fy(e,t)).find(e=>e?.type===`bone`);if(n)return n.transform.position;let r=sx.get(t.params);return r||(r=[Z(t.params,`length`),0,0],sx.set(t.params,r)),r}var lx=e=>new U().fromArray(e);function ux(e,t){return t.bones.map(t=>{let n=lx(t.bind),r=Fy(e,t.node),i=r?.type===`bone`?cx(e,r):[0,0,0];return{from:new V().applyMatrix4(n),to:new V(...i).applyMatrix4(n)}})}var dx=(e,t,n)=>{let r=n.clone().sub(t),i=r.lengthSq(),a=i>0?Math.min(1,Math.max(0,e.clone().sub(t).dot(r)/i)):0;return e.distanceTo(t.clone().addScaledVector(r,a))},fx=new WeakMap,px=(e,t)=>e[t*4]+e[t*4+1]+e[t*4+2]+e[t*4+3]<=0;function mx(e,t,n){let r=t.positions.length/3,i=n.bones.length,a=n.weights?.amounts.length===r*4?n.weights:void 0,o=a?Array.from({length:r},(e,t)=>t).filter(e=>px(a.amounts,e)):void 0,s=a&&o.length===0?[]:ux(e,n),c=`${a?`file;`:``}${s.map(({to:e})=>e.toArray().join(`,`)).join(`;`)}`,l=fx.get(t);if(l?.skin===n&&l.key===c)return l.weights;let u=new Float32Array(r*i);if(a)for(let e=0;e<r*4;e+=1)u[Math.floor(e/4)*i+a.bones[e]]+=a.amounts[e];let d=lx(n.bind),f=new V,p=Math.max(1e-9,n.outer-n.inner);for(let e of o??Array.from({length:r},(e,t)=>t)){f.fromArray(t.positions,e*3).applyMatrix4(d);let r=0,a=0,o=1/0;for(let t=0;t<i;t+=1){let c=dx(f,s[t].from,s[t].to);c<o&&(o=c,a=t);let l=Math.min(1,Math.max(0,(n.outer-c)/p)),d=c<=n.inner?1:l*l*(3-2*l);u[e*i+t]=d,r+=d}r<=0&&(u[e*i+a]=1,r=1);for(let t=0;t<i;t+=1)u[e*i+t]/=r}return fx.set(t,{skin:n,key:c,weights:u}),u}var hx=new WeakMap;function gx(e,t,n){let r=t.skin;if(!r||r.bones.length===0||n.positions.length===0)return n;let i=Wy(e,t.id),a=r.bones.map(t=>Fy(e,t.node)?Uy(e,t.node):void 0),o=r.bones.map(t=>{let n=Fy(e,t.node);return n?.type===`bone`?cx(e,n):void 0}),s=[r,i,...a,...o],c=hx.get(n)?.get(t.id);if(c&&c.inputs.length===s.length&&c.inputs.every((e,t)=>e===s[t]))return c.mesh;let l=mx(e,n,r),u=i.clone().invert(),d=lx(r.bind),f=r.bones.map((e,t)=>{let n=a[t],r=n?n.clone().multiply(lx(e.bind).invert()):new U;return u.clone().multiply(r).multiply(d).elements}),p=new Float32Array(n.positions.length),m=f.length;for(let e=0;e<p.length/3;e+=1){let t=n.positions[e*3],r=n.positions[e*3+1],i=n.positions[e*3+2],a=0,o=0,s=0;for(let n=0;n<m;n+=1){let c=l[e*m+n];if(c===0)continue;let u=f[n];a+=c*(u[0]*t+u[4]*r+u[8]*i+u[12]),o+=c*(u[1]*t+u[5]*r+u[9]*i+u[13]),s+=c*(u[2]*t+u[6]*r+u[10]*i+u[14])}p[e*3]=a,p[e*3+1]=o,p[e*3+2]=s}let h={...n,positions:p};return hx.has(n)||hx.set(n,new Map),hx.get(n).set(t.id,{inputs:s,mesh:h}),h}function _x(e,t){let n=t.type===`particles`?`particles`:`geometry`;return(t.warps??[]).flatMap(t=>{let r=Fy(e,t);return r?.type===`warp`&&sh[r.kind]===n?[{kind:r.kind,params:r.params,matrix:Uy(e,t).elements}]:[]})}var vx=e=>e.type===`particles`||e.skin!==void 0||(e.warps?.length??0)>0,yx=(e,t)=>e.length===t.length&&e.every((e,n)=>e===t[n]),bx=e=>e.flatMap(e=>[e.params,...Array.from(e.matrix)]),xx=(e,t,n,r)=>{let i=e.get(t)?.get(n);return i&&yx(i.inputs,r)?i.mesh:void 0},Sx=(e,t,n,r,i)=>{let a=e.get(t);return a||(a=new Map,e.set(t,a)),a.set(n,{inputs:r,mesh:i}),i},Cx=new WeakMap;function wx(e,t){let n=Wy(e,t.id),r=_x(e,t),i=[t.kind,e.now??0,...n.elements,...bx(r)];return xx(Cx,t.params,t.id,i)??Sx(Cx,t.params,t.id,i,kh(t.kind,t.params,e.now??0,n,r))}var Tx=new WeakMap;function Ex(e,t,n){let r=_x(e,t);if(r.length===0||n.positions.length===0)return n;let i=Wy(e,t.id),a=[...i.elements,...bx(r)],o=xx(Tx,n,t.id,a);if(o)return o;let s=i.clone().invert(),c=r.map(e=>{let t=new U().fromArray(Array.from(e.matrix));return{warp:e,world:t,inverse:t.clone().invert()}}),l=new Float32Array(n.positions.length),u=new V;for(let e=0;e<l.length;e+=3){u.fromArray(n.positions,e).applyMatrix4(i);for(let{warp:e,world:t,inverse:n}of c)u.applyMatrix4(n),u.z+=ph(e.kind,e.params,u.x,u.y),u.applyMatrix4(t);u.applyMatrix4(s).toArray(l,e)}return Sx(Tx,n,t.id,a,{...n,positions:l})}function Dx(e,t,n){return vx(t)?Ex(e,t,gx(e,t,t.type===`particles`?wx(e,t):n)):n}function Ox(e,t){let n=Dx(e,t,_y(t)??ey);return cu(n)>0?n:void 0}var kx=12,Ax=4,jx=16,Mx=1,Nx=e=>{let t=e[3]-e[0],n=e[4]-e[1],r=e[5]-e[2];return t<0?0:2*(t*n+n*r+r*t)};function Px(e){let t=Math.floor(e.length/9),n=new Float32Array(t*3),r=new Float32Array(t*3),i=new Float32Array(t*3);for(let a=0;a<t;a+=1)for(let t=0;t<3;t+=1){let o=e[a*9+t],s=e[a*9+3+t],c=e[a*9+6+t],l=Math.min(o,s,c),u=Math.max(o,s,c);n[a*3+t]=l,r[a*3+t]=u,i[a*3+t]=(l+u)/2}let a=new Uint32Array(t);for(let e=0;e<t;e+=1)a[e]=e;let o=new Float32Array(Math.max(1,2*t)*8),s=0,c=[{start:0,end:t,depth:0,parent:-1}];for(;c.length>0;){let{start:e,end:t,depth:l,parent:u}=c.pop(),d=s++;u>=0&&(o[u*8+3]=d);let f=[1/0,1/0,1/0,-1/0,-1/0,-1/0],p=[1/0,1/0,1/0,-1/0,-1/0,-1/0];for(let o=e;o<t;o+=1){let e=a[o];for(let t=0;t<3;t+=1)f[t]=Math.min(f[t],n[e*3+t]),f[t+3]=Math.max(f[t+3],r[e*3+t]),p[t]=Math.min(p[t],i[e*3+t]),p[t+3]=Math.max(p[t+3],i[e*3+t])}e===t&&f.splice(0,6,1,1,1,-1,-1,-1);for(let e=0;e<3;e+=1)o[d*8+e]=f[e],o[d*8+4+e]=f[e+3];let m=t-e,h=m>Ax&&l<30?Ix(a,e,t,n,r,i,p,Nx(f)):void 0,g=h?Rx(a,e,t,i,h,p):-1;if(g<0&&m>jx&&l<30&&(g=e+(m>>1)),g<=e||g>=t){o[d*8+3]=e,o[d*8+7]=m;continue}o[d*8+7]=-((h?.axis??0)+1),c.push({start:g,end:t,depth:l+1,parent:d},{start:e,end:g,depth:l+1,parent:-1})}return{nodes:o.slice(0,s*8),order:a}}var Fx=(e,t,n)=>Math.min(kx-1,Math.floor((e-t)/n*kx));function Ix(e,t,n,r,i,a,o,s){let c,l=n-t;if(!(s<=0)){for(let u=0;u<3;u+=1){let d=o[u],f=o[u+3]-d;if(!(f>0))continue;let p=Array(kx).fill(0),m=Array.from({length:kx},()=>[1/0,1/0,1/0,-1/0,-1/0,-1/0]);for(let o=t;o<n;o+=1){let t=e[o],n=Fx(a[t*3+u],d,f);p[n]+=1;let s=m[n];for(let e=0;e<3;e+=1)s[e]=Math.min(s[e],r[t*3+e]),s[e+3]=Math.max(s[e+3],i[t*3+e])}let h=Array(kx).fill(0),g=[1/0,1/0,1/0,-1/0,-1/0,-1/0],_=0;for(let e=0;e<kx-1;e+=1)_+=p[e],Lx(g,m[e]),h[e]=_===0?1/0:Nx(g)*_;g.splice(0,6,1/0,1/0,1/0,-1/0,-1/0,-1/0);let v=0;for(let e=kx-1;e>0;--e){if(v+=p[e],Lx(g,m[e]),v===0||!Number.isFinite(h[e-1]))continue;let t=Mx+(h[e-1]+Nx(g)*v)/s;t<l&&(l=t,c={axis:u,bin:e-1})}}return c}}function Lx(e,t){for(let n=0;n<3;n+=1)e[n]=Math.min(e[n],t[n]),e[n+3]=Math.max(e[n+3],t[n+3])}function Rx(e,t,n,r,i,a){let o=a[i.axis],s=a[i.axis+3]-o,c=t,l=n-1;for(;c<=l;)if(Fx(r[e[c]*3+i.axis],o,s)<=i.bin)c+=1;else{let t=e[c];e[c]=e[l],e[l]=t,--l}return c}var zx={"payload.encode":e=>m_(e.raw,e.compress),"payload.decode":e=>h_(e.stored,e.flags,e.rawLength,e.sha256,e.maxRawLength),"bvh.build":async e=>Px(e.positions),"probe.capabilities":async()=>{let e=globalThis;return{secureContext:e.isSecureContext===!0,webCrypto:!!e.crypto?.subtle,webGpu:!!e.navigator?.gpu,compression:typeof CompressionStream==`function`,offscreenCanvas:typeof OffscreenCanvas==`function`,webGl2:Bx()}}};function Bx(){try{let e=typeof OffscreenCanvas==`function`?new OffscreenCanvas(1,1).getContext(`webgl2`):null;return e?.getExtension(`WEBGL_lose_context`)?.loseContext(),e!==null}catch{return!1}}function Vx(e){let t=new Set,n=e=>{if(ArrayBuffer.isView(e))e.buffer instanceof ArrayBuffer&&t.add(e.buffer);else if(e instanceof ArrayBuffer)t.add(e);else if(e&&typeof e==`object`)for(let t of Object.values(e))n(t)};return n(e),[...t]}var Hx=`shumbark.compute.v1`,Ux=class{createWorker;#e;#t;#n=`idle`;#r=``;#i=1;#a=new Map;constructor(e){this.createWorker=e}get mode(){return this.#n}get reason(){return this.#r}async run(e,t){let n=await this.#o();if(!n)return zx[e](t);let r=this.#i++;return new Promise((i,a)=>{this.#a.set(r,{resolve:i,reject:a});try{n.postMessage({protocol:Hx,id:r,kernel:e,input:t},Vx(t))}catch(e){this.#a.delete(r),a(e instanceof Error?e:Error(`The worker refused the calculation.`))}})}dispose(){this.#u(`The Studio closed.`),this.#e?.terminate(),this.#e=void 0}async#o(){if(this.#n!==`in-thread`){if(this.#e)return this.#e;if(!this.createWorker){this.#l(`This host provides no worker.`);return}return this.#t??=this.createWorker().then(e=>(e.onmessage=e=>this.#s(e.data),e.onerror=e=>{e.preventDefault(),this.#c(`The compute worker stopped with an error.`)},e.onmessageerror=()=>this.#c(`The compute worker sent an unreadable message.`),this.#e=e,this.#n=`worker`,e),e=>{this.#l(e instanceof Error?`The worker could not start: ${e.message}`:`The worker could not start.`)}),this.#t}}#s(e){if(!e||e.protocol!==`shumbark.compute.v1`)return;let t=this.#a.get(e.id);t&&(this.#a.delete(e.id),e.ok?t.resolve(e.output):t.reject(Error(e.message)))}#c(e){this.#e?.terminate(),this.#e=void 0,this.#u(e),this.#l(e)}#l(e){this.#n=`in-thread`,this.#r=e}#u(e){for(let t of this.#a.values())t.reject(Error(e));this.#a.clear()}};function Wx(e,t){let n=e.maps?.[t];if(!n)return;let{params:r}=e,i=Z(r,R_[t].key)/100,a=e=>i<1?{map:n,kind:`color`,over:{color:e,amount:i}}:{map:n,kind:`color`};switch(t){case`diffuse`:return a($l(r,`diffuse`));case`self_illumination`:return a(Gx($l(r,`diffuse`),Z(r,`self_illumination`)/100));case`normal`:return{map:n,kind:`data`};default:return{map:n,kind:`levels`,levels:{...n.type===`bitmap`?{mono:eu(n.params,`mono`),invert:Q(n.params,`invert`)}:{},...i<1&&t!==`bump`?{blend:{from:t===`opacity`?1:Z(r,t)/100,amount:i}}:{},...t===`glossiness`?{rough:!0}:{}}}}}var Gx=(e,t)=>[16,8,0].reduce((n,r)=>n|Math.round((e>>r&255)*t)<<r,0),Kx=e=>JSON.stringify([e.map.type,e.map.params,e.map.image?.sha256??null,e.kind,e.over??null,e.levels??null]),qx=class{options;#e=new Map;#t=!1;constructor(e){this.options=e}key(e,t){let n=Wx(e,t);return n?Kx(n):void 0}channel(e,t){let n=Wx(e,t);if(!n)return;let r=Kx(n),i=this.#e.get(r);return i||(i={},this.#e.set(r,i),this.#n(r,i,n)),i.texture}async ready(){await Promise.all([...this.#e.values()].map(e=>e.pending))}keep(e){for(let[t,n]of this.#e)e.has(t)||(n.texture?.dispose(),this.#e.delete(t))}dispose(){this.#t=!0,this.keep(new Set)}#n(e,t,n){let{map:r}=n;if(r.type!==`bitmap`){let e=this.options.size,i=new Uint8Array(tf(r,{size:e,...n.levels?{levels:n.levels}:{},...n.over?{over:n.over}:{}}).buffer);t.texture=this.#r(new Yr(i,e,e),n);return}let i=r.image;i?.bytes&&(t.pending=(async()=>{try{let r=await w_(i,void 0,n.kind!==`color`),a=n.levels||n.over?Jx(r,n):r;if(a!==r&&r.close(),this.#t||this.#e.get(e)!==t){a instanceof ImageBitmap&&a.close();return}let o=new Pt(a);o.flipY=!1,t.texture=this.#r(o,n),this.options.onReady?.()}catch{}finally{t.pending=void 0}})())}#r(e,t){return e.wrapS=e.wrapT=a,e.repeat.set(Z(t.map.params,`u_tile`),Z(t.map.params,`v_tile`)),e.minFilter=p,e.generateMipmaps=!0,e.anisotropy=this.options.anisotropy??4,e.colorSpace=t.kind===`color`?We:``,e.needsUpdate=!0,e}};function Jx(e,t){let n=document.createElement(`canvas`);n.width=e.width,n.height=e.height;let r=t.levels,i=n.getContext(`2d`,{willReadFrequently:r!==void 0});if(!i)throw Error(`No 2D canvas.`);if(t.over&&(i.fillStyle=`#${t.over.color.toString(16).padStart(6,`0`)}`,i.fillRect(0,0,n.width,n.height),i.globalAlpha=t.over.amount),i.drawImage(e,0,0),r){let e=i.getImageData(0,0,n.width,n.height),t=e.data;for(let e=0;e<t.length;e+=4)t[e]=t[e+1]=t[e+2]=ef(t[e],t[e+1],t[e+2],t[e+3],r),t[e+3]=255;i.putImageData(e,0,0)}return n}var Yx={top:{right:[1,0,0],up:[0,1,0]},bottom:{right:[1,0,0],up:[0,-1,0]},front:{right:[1,0,0],up:[0,0,1]},back:{right:[-1,0,0],up:[0,0,1]},left:{right:[0,-1,0],up:[0,0,1]},right:{right:[0,1,0],up:[0,0,1]}},Xx=89*Math.PI/180,Zx=45;function Qx(e,t){let n=t.spacing*10;return e===`perspective`?{kind:`perspective`,target:[0,0,0],distance:n*3,yaw:-Math.PI/4,pitch:Math.PI/6,fov:Zx}:{kind:`ortho`,type:e,target:[0,0,0],halfHeight:n}}function $x(e,t){return[e[1]*t[2]-e[2]*t[1],e[2]*t[0]-e[0]*t[2],e[0]*t[1]-e[1]*t[0]]}function eS(e,t=0){if(e.kind===`ortho`){let{right:n,up:r}=Yx[e.type],i=$x(n,r),a=Math.max(1e4,e.halfHeight*100,2*(t+Math.hypot(...e.target)));return{position:[e.target[0]+i[0]*a,e.target[1]+i[1]*a,e.target[2]+i[2]*a],right:n,up:r,forward:[-i[0],-i[1],-i[2]]}}let n=Math.cos(e.pitch),r=[n*Math.cos(e.yaw),n*Math.sin(e.yaw),Math.sin(e.pitch)],i=[e.target[0]+r[0]*e.distance,e.target[1]+r[1]*e.distance,e.target[2]+r[2]*e.distance],a=[-r[0],-r[1],-r[2]],o=[-Math.sin(e.yaw),Math.cos(e.yaw),0],s=e.roll??0,c=$x(a,o),l=s===0?o:[0,1,2].map(e=>o[e]*Math.cos(s)+c[e]*Math.sin(s));return{position:i,right:l,up:$x(l,a),forward:a}}function tS(e,t){return t/(2*(e.kind===`ortho`?e.halfHeight:e.distance*Math.tan(e.fov/2*Math.PI/180)))}function nS(e,t,n=0,r){let i=eS(e,n),a;if(e.kind===`ortho`){let n=r instanceof io?r:new io;n.left=-e.halfHeight*t,n.right=e.halfHeight*t,n.top=e.halfHeight,n.bottom=-e.halfHeight,n.near=1,n.far=rS(i.position,e.target)*2,a=n}else{let n=r instanceof $a?r:new $a;n.fov=e.fov,n.aspect=t,n.near=Math.max(1e-4,e.distance*.001),n.far=e.distance*1e3,a=n}return a.position.set(...i.position),a.up.set(...i.up),a.lookAt(...e.target),a.updateProjectionMatrix(),a.updateMatrixWorld(),{camera:a,frame:i}}function rS(e,t){return Math.hypot(e[0]-t[0],e[1]-t[1],e[2]-t[2])}var iS=Math.PI/180,aS=(e,t,n)=>Math.min(n,Math.max(t,e)),oS=(e,t)=>2*Math.atan(Math.tan(e*iS/2)/t)/iS;function sS(e,t){let n=Wv(e.transform.rotation),r=new V(0,0,-1).applyQuaternion(n),i=new V(1,0,0).applyQuaternion(n),a=Z(e.params,`target_distance`),[o,s,c]=e.transform.position,l=Math.asin(aS(-r.z,-1,1)),u=Math.hypot(r.x,r.y)>1e-9?Math.atan2(-r.y,-r.x):Math.atan2(-i.x,i.y),d=new V(-Math.sin(u),Math.cos(u),0),f=Math.atan2(d.clone().cross(i).dot(r),d.dot(i));return{kind:`perspective`,target:[o+r.x*a,s+r.y*a,c+r.z*a],distance:a,yaw:u,pitch:l,fov:oS(Z(e.params,`fov`),t),...Math.abs(f)>1e-9?{roll:f}:{}}}var cS=.53,lS=128e3,uS=Math.PI/180,dS=[0,31,59,90,120,151,181,212,243,273,304,334],fS=[.68,.55,.44],pS=(e,t,n)=>.2126*e+.7152*t+.0722*n;function mS(e){let t,n,r;if(eu(e,`position`)===`manual`){let i=Z(e,`azimuth`)*uS,a=Z(e,`altitude`)*uS;t=Math.sin(i)*Math.cos(a),n=Math.cos(i)*Math.cos(a),r=Math.sin(a)}else{let i=dS[Math.min(12,Math.max(1,Z(e,`month`)))-1]+Z(e,`day`),a=-23.44*uS*Math.cos(2*Math.PI*(i+10)/365),o=(Z(e,`hour`)-12)*15*uS,s=Z(e,`latitude`)*uS;t=-Math.cos(a)*Math.sin(o),n=Math.cos(s)*Math.sin(a)-Math.sin(s)*Math.cos(a)*Math.cos(o),r=Math.sin(s)*Math.sin(a)+Math.cos(s)*Math.cos(a)*Math.cos(o)}let i=Z(e,`north`)*uS;return[t*Math.cos(i)-n*Math.sin(i),t*Math.sin(i)+n*Math.cos(i),r]}function hS(e){let t=mS(e),n=Math.asin(Math.max(-1,Math.min(1,t[2])))/uS;if(n<=0)return{direction:t,color:[1,1,1],lux:0};let r=1/(Math.sin(n*uS)+.50572*(n+6.07995)**-1.6364),i=.04608*Z(e,`turbidity`)-.04586,[a,o,s]=fS.map(e=>Math.exp(-r*(.008735*e**-4.08+i*e**-1.3))),c=pS(a,o,s);return{direction:t,color:[a/c,o/c,s/c],lux:lS*c}}var gS=[[.1787,-1.463,-.3554,.4275,-.0227,5.3251,.1206,-2.5771,-.067,.3703],[-.0193,-.2592,-.0665,8e-4,-4e-4,.2125,-.0641,-.8989,-.0033,.0452],[-.0167,-.2608,-.095,.0092,-.0079,.2102,-.0441,-1.6537,-.0109,.0529]],_S=[[.00166,-.00375,.00209,0],[-.02903,.06377,-.03202,.00394],[.11693,-.21196,.06052,.25886]],vS=[[.00275,-.0061,.00317,0],[-.04214,.0897,-.04153,.00516],[.15346,-.26756,.0667,.26688]];function yS(e,t){let n=t,r=Math.hypot(...e)||1,i=e[2]/r,a=Math.min(1,Math.max(0,(i+Math.sin(6*uS))/Math.sin(6*uS))),o=Math.hypot(e[0],e[1])||1,s=Math.max(0,i),c=i>=0?[e[0]/r,e[1]/r,i]:[e[0]/o,e[1]/o,0],l=Math.acos(s),u=gS.map(e=>[0,1,2,3,4].map(t=>e[t*2]*n+e[t*2+1])),d=(e,t,n)=>(1+e[0]*Math.exp(e[1]/Math.max(Math.cos(t),.01)))*(1+e[2]*Math.exp(e[3]*n)+e[4]*Math.cos(n)**2),f=(4/9-n/120)*(Math.PI-2*l),p=e=>[n*n,n,1].reduce((t,n,r)=>t+n*(((e[r][0]*l+e[r][1])*l+e[r][2])*l+e[r][3]),0),m=[Math.max(0,(4.0453*n-4.971)*Math.tan(f)-.2155*n+2.4192)*1e3*a,p(_S),p(vS)],h=u.map(e=>d(e,0,l)),g=(e,t,n)=>{let r=Math.acos(Math.max(0,Math.min(1,n))),i=Math.acos(Math.max(-1,Math.min(1,e*c[0]+t*c[1]+n*c[2]))),[a,o,s]=u.map((e,t)=>m[t]*d(e,r,i)/h[t]),l=o/s*a,f=(1-o-s)/s*a;return[Math.max(0,3.2406*l-1.5372*a-.4986*f),Math.max(0,-.9689*l+1.8758*a+.0415*f),Math.max(0,.0557*l-.204*a+1.057*f)]};return(e,t,n)=>{let r=Math.hypot(e,t,n)||1;if(n>=0)return g(e/r,t/r,n/r);let i=Math.hypot(e,t)||1,a=.3*pS(...g(e/i,t/i,0));return[a,a,a]}}function bS(e,t=256){let n=t/2,r=yS(mS(e),Z(e,`turbidity`)),i=Z(e,`sky_multiplier`),a=new Float32Array(t*n*3);for(let e=0;e<n;e+=1){let o=(e+.5)/n*Math.PI;for(let n=0;n<t;n+=1){let s=((n+.5)/t-.5)*2*Math.PI,c=r(Math.sin(o)*Math.cos(s),Math.sin(o)*Math.sin(s),Math.cos(o));for(let r=0;r<3;r+=1)a[(e*t+n)*3+r]=c[r]*i}}return{width:t,height:n,data:a}}function xS(e){let t=e=>{let t=Math.min(25e3,Math.max(1667,e)),n=1e3/t,r=n*n,i=r*n,a=t<=4e3?-.2661239*i-.2343589*r+.8776956*n+.17991:-3.0258469*i+2.1070379*r+.2226347*n+.24039,o=t<=2222?-1.1063814*a**3-1.3481102*a**2+2.18555832*a-.20219683:t<=4e3?-.9549476*a**3-1.37418593*a**2+2.09137015*a-.16748867:3.081758*a**3-5.8733867*a**2+3.75112997*a-.37001483,s=a/o,c=(1-a-o)/o;return[3.2406*s-1.5372-.4986*c,-.9689*s+1.8758+.0415*c,.0557*s-.204+1.057*c]},n=t(6500),r=t(e).map((e,t)=>Math.max(0,e/n[t])),i=pS(...r)||1;return[r[0]/i,r[1]/i,r[2]/i]}var SS=e=>[e>>16&255,e>>8&255,e&255],CS=(e,t,n)=>[e[0]+(t[0]-e[0])*n,e[1]+(t[1]-e[1])*n,e[2]+(t[2]-e[2])*n];function wS(e,t){return t>=0?CS(SS(e.horizon),SS(e.zenith),Math.sqrt(t)):CS(SS(e.horizon),SS(e.ground),Math.min(1,-t*6))}var TS=[(e,t)=>[1,-t,-e],(e,t)=>[-1,-t,e],(e,t)=>[e,1,t],(e,t)=>[e,-1,-t],(e,t)=>[e,-t,1],(e,t)=>[-e,-t,-1]];function ES(e,t=32){let n=new _i(TS.map(n=>{let r=new Uint8Array(t*t*4);for(let i=0;i<t;i+=1)for(let a=0;a<t;a+=1){let[o,s,c]=n(2*(a+.5)/t-1,2*(i+.5)/t-1),l=wS(e,c/Math.hypot(o,s,c)),u=(i*t+a)*4;r[u]=Math.round(l[0]),r[u+1]=Math.round(l[1]),r[u+2]=Math.round(l[2]),r[u+3]=255}return new Yr(r,t,t)}));return n.colorSpace=We,n.generateMipmaps=!1,n.minFilter=d,n.needsUpdate=!0,n}var DS=e=>ES({zenith:e,horizon:e,ground:e},16),OS=new WeakMap;function kS(e,t){let n=OS.get(e);return n===void 0&&(n=e.data.reduce((e,t)=>Math.max(e,t),0),OS.set(e,n)),Math.max(1,n*t/6e4)}function AS(e,t,n,r=0){let i=(Math.atan2(t,e)-r)/(2*Math.PI)+.5;return[i-Math.floor(i),Math.acos(Math.max(-1,Math.min(1,n/(Math.hypot(e,t,n)||1))))/Math.PI]}function jS(e,t,n,r,i=0){let{width:a,height:o,data:s}=e,[c,l]=AS(t,n,r,i),u=c*a-.5,d=Math.min(o-1,Math.max(0,l*o-.5)),f=Math.floor(u),p=Math.floor(d),m=u-f,h=d-p,g=[0,0,0];for(let[e,t,n]of[[0,0,(1-m)*(1-h)],[1,0,m*(1-h)],[0,1,(1-m)*h],[1,1,m*h]]){let r=(Math.min(o-1,p+t)*a+((f+e)%a+a)%a)*3;for(let e=0;e<3;e+=1)g[e]+=s[r+e]*n}return g}function MS(e,t,n,r){let i=new _i(TS.map(i=>{let a=new Uint16Array(t*t*4);for(let o=0;o<t;o+=1)for(let s=0;s<t;s+=1){let[c,l,u]=i(2*(s+.5)/t-1,2*(o+.5)/t-1),d=jS(e,-c,l,u,n),f=(o*t+s)*4;for(let e=0;e<3;e+=1)a[f+e]=ir.toHalfFloat(Math.min(65e3,d[e]*r));a[f+3]=ir.toHalfFloat(1)}return new Yr(a,t,t,k,x)}));return i.type=x,i.generateMipmaps=!1,i.minFilter=d,i.needsUpdate=!0,i}new V,new W,new W(16777215);var NS=e=>Z(e.params,R_.bump.key)/100*12;function PS(e,t=1){let n=e.faceVertices.length,r=new Float32Array(n*3);for(let t=0;t<n;t+=1){let n=e.faceVertices[t]*3;r[t*3]=e.positions[n],r[t*3+1]=e.positions[n+1],r[t*3+2]=e.positions[n+2]}let i=new Cr;i.setAttribute(`position`,new cr(r,3)),i.setAttribute(`normal`,new cr(pu(e),3)),e.uvs&&e.uvs.length===n*2&&i.setAttribute(`uv`,new cr(e.uvs,2));let a=du(e);if(t<=1)i.setIndex(new cr(a,1)),i.addGroup(0,a.length,0);else{let n=Array.from({length:t},()=>[]),r=0;for(let i=0;i<cu(e);i+=1){let o=n[J_(au(e,i),t)],s=r+(e.faceStarts[i+1]-e.faceStarts[i]-2)*3;for(;r<s;r+=1)o.push(a[r])}let o=new Uint32Array(a.length),s=0;n.forEach((e,t)=>{o.set(e,s),i.addGroup(s,e.length,t),s+=e.length}),i.setIndex(new cr(o,1))}return i.computeBoundingSphere(),i}var FS=e=>e.type===`light`||e.type===`camera`||e.type===`dummy`||e.type===`target`||e.type===`bone`||e.type===`warp`||e.type===`particles`,IS=16,LS=e=>e;function RS(e,t=new U){return qv({...e.transform,scale:[1,1,1]},t)}function zS(e,t){let n=t/2;for(let[t,r]of[[0,1],[1,3],[3,2],[2,0],[4,5],[5,7],[7,6],[6,4],[0,4],[1,5],[2,6],[3,7]]){let i=e=>[e&1?n:-n,e&2?n:-n,e&4?n:-n];e.push(...i(t),...i(r))}}function BS(e,t,n){let r=t/2,i=n/2;e.push(-r,-i,0,r,-i,0,r,-i,0,r,i,0,r,i,0,-r,i,0,-r,i,0,-r,-i,0)}function VS(e,t){if(t.type===`particles`){BS(e,Z(t.params,`width`),Z(t.params,`length`)),YS(e,0,Math.max(Z(t.params,`width`),Z(t.params,`length`))/2);return}let n=t.kind===`deflector`?0:Z(t.params,`icon_size`);if(t.kind===`gravity`||t.kind===`wind`)BS(e,n,n),YS(e,0,n),t.kind===`wind`&&BS(e,n*.5,n*.5);else if(t.kind===`deflector`){let n=Z(t.params,`width`),r=Z(t.params,`length`);BS(e,n,r),e.push(-n/2,-r/2,0,n/2,r/2,0,-n/2,r/2,0,n/2,-r/2,0)}else if(t.kind===`ripple`)for(let t of[1/3,2/3,1])KS(e,n/2*t*2,0,IS*2);else for(let t of[-n,0,n])for(let r=0;r<24;r+=1){let i=-n+2*n*r/24,a=-n+2*n*(r+1)/24,o=e=>Math.sin(e/n*Math.PI*2)*n*.25;e.push(t,i,o(i),t,a,o(a))}}function HS(e,t,n){let r=new V(...t),i=r.length();if(i<1e-9)return;let a=r.clone().normalize(),o=new V(...Math.abs(a.z)<.9?[0,0,1]:[0,1,0]).cross(a).normalize().multiplyScalar(n/2),s=a.clone().cross(o),c=a.clone().multiplyScalar(Math.min(i*.2,n)),l=[c.clone().add(o),c.clone().add(s),c.clone().sub(o),c.clone().sub(s)];l.forEach((n,r)=>{let i=l[(r+1)%4];e.push(0,0,0,n.x,n.y,n.z,n.x,n.y,n.z,i.x,i.y,i.z,n.x,n.y,n.z,...t)})}function US(e,t,n){let r=[];if(e.type===`bone`)HS(r,n??[Z(e.params,`length`),0,0],Z(e.params,`width`));else if(e.type===`camera`)XS(r,t);else if(e.type===`dummy`)zS(r,Z(e.params,`size`));else if(e.type===`target`)zS(r,t*.4);else if(e.type===`warp`||e.type===`particles`)VS(r,e);else if(e.kind===`omni`)GS(r,t*.5);else if(e.kind===`spot`)GS(r,t*.3),qS(r,t*1.2,t*.45,8,!0);else if(e.kind===`area`)WS(r,Z(e.params,`width`),Z(e.params,`length`)),YS(r,0,t);else if(e.kind===`sun`){GS(r,t*.3),KS(r,t*.55,0,8);let n=new V(...mS(e.params)).negate().applyQuaternion(Wv(e.transform.rotation).invert()).multiplyScalar(t*1.8);r.push(0,0,0,n.x,n.y,n.z)}else GS(r,t*.3),JS(r,t*.35,0,-t*1.4,8),YS(r,t*1.4,t);let[i,a,o]=e.transform.scale;for(let e=0;e<r.length;e+=3)r[e]*=i,r[e+1]*=a,r[e+2]*=o;return new Float32Array(r)}function WS(e,t,n){let r=t/2,i=n/2;e.push(-r,-i,0,r,-i,0,r,-i,0,r,i,0,r,i,0,-r,i,0,-r,i,0,-r,-i,0,-r,-i,0,r,i,0,r,-i,0,-r,i,0)}function GS(e,t){let n=[[t,0,0],[-t,0,0],[0,t,0],[0,-t,0],[0,0,t],[0,0,-t]];for(let t=0;t<6;t+=1)for(let r=t+1;r<6;r+=1)Math.floor(t/2)!==Math.floor(r/2)&&e.push(...n[t],...n[r])}function KS(e,t,n,r){for(let i=0;i<r;i+=1){let a=i/r*Math.PI*2,o=(i+1)/r*Math.PI*2;e.push(Math.cos(a)*t,Math.sin(a)*t,n,Math.cos(o)*t,Math.sin(o)*t,n)}}function qS(e,t,n,r,i){if(KS(e,n,-t,r),i)for(let[r,i]of[[1,0],[0,1],[-1,0],[0,-1]])e.push(0,0,0,r*n,i*n,-t)}function JS(e,t,n,r,i){KS(e,t,n,i),KS(e,t,r,i);for(let[i,a]of[[1,0],[0,1],[-1,0],[0,-1]])e.push(i*t,a*t,n,i*t,a*t,r)}function YS(e,t,n){let r=-t-n*.6;e.push(0,0,-t,0,0,r);for(let[t,i]of[[1,0],[0,1],[-1,0],[0,-1]])e.push(t*n*.15,i*n*.15,r+n*.25,0,0,r)}function XS(e,t){let n=(t,n,r,i,a,o)=>{let s=[[t,r],[n,r],[n,i],[t,i]];s.forEach(([t,n],r)=>{let[i,c]=s[(r+1)%4];e.push(t,n,a,i,c,a,t,n,o,i,c,o,t,n,a,t,n,o)})},r=t*.35,i=t*.45;n(-r,r,-i,i,t*.2,t*1.2);let a=[[-.45,-.35],[.45,-.35],[.45,.35],[-.45,.35]],o=[[-.2,-.18],[.2,-.18],[.2,.18],[-.2,.18]];for(let n=0;n<4;n+=1){let[r,i]=a[n],[s,c]=a[(n+1)%4],[l,u]=o[n],[d,f]=o[(n+1)%4];e.push(r*t,i*t,-t*.3,s*t,c*t,-t*.3),e.push(l*t,u*t,t*.2,d*t,f*t,t*.2),e.push(l*t,u*t,t*.2,r*t,i*t,-t*.3)}let s=i+t*.1;e.push(-r*.6,s,t*.7,r*.6,s,t*.7,r*.6,s,t*.7,0,s+t*.3,t*.7,0,s+t*.3,t*.7,-r*.6,s,t*.7)}function ZS(e,t){let n=new zn,r=new U,i=new V;for(let a of e.nodes){if(a.type===`foreign`||a.hidden||t&&!t.has(a.id))continue;if(FS(a)){let t=Jy(e,a),o=US(t,LS(e.grid.spacing),a.type===`bone`?cx(e,a):void 0);RS(t,r);for(let e=0;e<o.length;e+=3)n.expandByPoint(i.fromArray(o,e).applyMatrix4(r));continue}if(!e_(a))continue;let o=vy(a);if(!o)continue;let{min:s,max:c}=o;r.copy(Wy(e,a.id));for(let e=0;e<8;e+=1)n.expandByPoint(i.set(e&1?c[0]:s[0],e&2?c[1]:s[1],e&4?c[2]:s[2]).applyMatrix4(r))}return n.isEmpty()?void 0:{min:[n.min.x,n.min.y,n.min.z],max:[n.max.x,n.max.y,n.max.z]}}var QS={min:1e-4,max:1e8},$S={min:.001,max:1e9},eC=.008,tC=(e,t,n)=>Math.min(n,Math.max(t,e)),nC=(e,t,n)=>[e[0]+t[0]*n,e[1]+t[1]*n,e[2]+t[2]*n];function rC(e){if(e.button===1)return e.altKey&&e.ctrlKey?`zoom`:`pan`;if(e.altKey){if(e.button===2)return`zoom`;if(e.button===0)return e.shiftKey||e.metaKey?`pan`:e.ctrlKey?`zoom`:`orbit`}}function iC(e,t){return Math.exp(tC(t-e,-400,400)*.006)}function aC(e,t){let n=t===1?e*16:t===2?e*400:e;return Math.exp(tC(n,-400,400)*.0015)}function oC(e,t,n,r){if(e.kind===`perspective`)return{...e,distance:tC(e.distance*t,$S.min,$S.max)};let i=tC(e.halfHeight*t,QS.min,QS.max),{right:a,up:o}=eS(e),s=n.x*r*(e.halfHeight-i),c=n.y*(e.halfHeight-i);return{...e,halfHeight:i,target:nC(nC(e.target,a,s),o,c)}}function sC(e,t,n,r){let i=1/tS(e,Math.max(1,r)),{right:a,up:o}=eS(e);return{...e,target:nC(nC(e.target,a,-t*i),o,n*i)}}function cC(e,t,n){return e.kind===`perspective`?{...e,yaw:e.yaw-t*eC,pitch:tC(e.pitch+n*eC,-Xx,Xx)}:e}var lC=2048,uC=1024,dC=8192*8192,fC=e=>[`#?RADIANCE`,`#?RGBE`].some(t=>[...t].every((t,n)=>e[n]===t.charCodeAt(0))),pC=new Map,mC=new Set;function hC(e,t){pC.set(e,t),pC.size>3&&pC.delete(pC.keys().next().value)}function gC(e){if(!e.bytes||mC.has(e.sha256))return;let t=pC.get(e.sha256);if(!t){try{t=_C(e.bytes)}catch(t){if(!(t instanceof x_))throw t;mC.add(e.sha256);return}hC(e.sha256,t)}return t}function _C(e){if(!fC(e))throw new x_(`It is not a Radiance .hdr picture.`);let t=0,n=()=>{let n=t;for(;t<e.length&&e[t]!==10;)t+=1;if(t>=e.length)throw new x_(`The .hdr picture ends inside its header.`);return String.fromCharCode(...e.subarray(n,t++))};for(let e=n();e.trim()!==``;e=n())if(e.startsWith(`FORMAT=`)&&e.trim()!==`FORMAT=32-bit_rle_rgbe`)throw new x_(`The .hdr picture is not in RGBE colours.`);let r=/^-Y (\d+) \+X (\d+)\s*$/.exec(n());if(!r)throw new x_(`The .hdr picture's rows are in an order this release does not read.`);let i=Number(r[1]),a=Number(r[2]);if(a<1||i<1||a>32768||i>32768)throw new x_(`The .hdr picture's size is out of range.`);if(a*i>dC)throw new x_(`The .hdr picture has more pixels than this release reads (8192 by 8192).`);let o=Math.max(Math.ceil(a/lC),Math.ceil(i/uC)),s=Math.max(1,Math.floor(a/o)),c=Math.max(1,Math.floor(i/o)),l=new Float32Array(s*c*3),u=new Uint8Array(a*4),d=1/(o*o);for(let n=0;n<i;n+=1){t=vC(e,t,u,a);let r=Math.floor(n/o);if(!(r>=c))for(let e=0;e<Math.min(a,s*o);e+=1){let t=u[e*4+3];if(t===0)continue;let n=2**(t-136)*d,i=(r*s+Math.floor(e/o))*3;for(let t=0;t<3;t+=1)l[i+t]+=(u[e*4+t]+.5)*n}}return{width:s,height:c,data:l}}function vC(e,t,n,r){if(!(r>=8&&r<32768&&e[t]===2&&e[t+1]===2&&(e[t+2]<<8|e[t+3])===r)){if(t+r*4>e.length)throw new x_(`The .hdr picture ends early.`);return n.set(e.subarray(t,t+r*4)),t+r*4}t+=4;for(let i=0;i<4;i+=1)for(let a=0;a<r;){if(t>=e.length)throw new x_(`The .hdr picture ends early.`);let o=e[t++];if(o>128){if(o-=128,a+o>r)throw new x_(`The .hdr picture's rows are malformed.`);for(let r=0;r<o;r+=1)n[(a+r)*4+i]=e[t];t+=1}else{if(o===0||a+o>r||t+o>e.length)throw new x_(`The .hdr picture's rows are malformed.`);for(let r=0;r<o;r+=1)n[(a+r)*4+i]=e[t+r];t+=o}a+=o}return t}var yC=class extends Error{},bC=4096;function xC(e){let t=e.split(/\r\n|\r|\n/),n=t.findIndex(e=>/^\s*TILT\s*=/i.test(e));if(n<0)throw new yC(`It is not an IES light profile: it has no TILT line.`);let r=t[n].replace(/^\s*TILT\s*=\s*/i,``).trim().toUpperCase(),i=t.slice(n+1).join(` `).split(/[\s,]+/).filter(Boolean),a=0,o=()=>{if(a>=i.length)throw new yC(`The profile ends before its candela values do.`);let e=Number(i[a++]);if(!Number.isFinite(e))throw new yC(`The profile holds something other than numbers after its TILT line.`);return e},s=(e,t,n)=>{if(!Number.isInteger(e)||e<1||e>t)throw new yC(`The profile's number of ${n} is not one this release reads.`);return e};if(r===`INCLUDE`){o();let e=s(o(),bC,`tilt angles`);for(let t=0;t<e*2;t+=1)o()}o(),o();let c=o(),l=s(o(),bC,`vertical angles`),u=s(o(),bC,`horizontal angles`),d=o();for(let e=0;e<4;e+=1)o();let f=o();if(o(),o(),d!==1)throw new yC(`This release reads type C photometry, which nearly every luminaire's file has; this file's is type ${d===2?`B`:d===3?`A`:`unknown`}.`);let p=Array.from({length:l},o),m=Array.from({length:u},o),h=Array.from({length:l*u},o),g=(e,t)=>e.every((n,r)=>n>=0&&n<=t&&(r===0||n>e[r-1]));if(!g(p,180)||!g(m,360))throw new yC(`The profile's angles do not rise from 0 to 180 and 360 degrees.`);let _=Math.abs(c*f)>0?Math.abs(c*f):1,v=Math.max(...h);if(!(v>0)||h.some(e=>e<0))throw new yC(`The profile gives no light, or light below none.`);let y=new Float32Array(8320);for(let e=0;e<65;e+=1){let[t,n,r]=CC(m,e/64*360);for(let i=0;i<128;i+=1){let a=i/127*180,o=SC(p,h,t,a)*(1-r)+SC(p,h,n,a)*r;y[e*128+i]=o/v}}let b=0;for(let e=0;e<64;e+=1)for(let t=0;t<128;t+=1)b+=y[e*128+t]*Math.sin(t/127*Math.PI);return b*=Math.PI/127*(2*Math.PI/64),{values:y,peak:v*_,flux:b}}function SC(e,t,n,r){let i=e.length-1,a=n*e.length;if(i===0)return r===e[0]?t[a]:0;if(r<e[0]||r>e[i])return 0;let o=0;for(;o<i-1&&e[o+1]<r;)o+=1;let s=(r-e[o])/(e[o+1]-e[o]);return t[a+o]*(1-s)+t[a+o+1]*s}function CC(e,t){let n=e[0],r=e[e.length-1];if(e.length===1)return[0,0,0];let i=t%360;if(n===0&&r===90?(i%=180,i>90&&(i=180-i)):n===0&&r===180?i>180&&(i=360-i):n===90&&r===270&&(i<90?i=180-i:i>270&&(i=540-i)),i<=n)return[0,0,0];if(i>=r)return n===0&&r>180?[e.length-1,0,(i-r)/(360-r)]:[e.length-1,e.length-1,0];let a=0;for(;e[a+1]<i;)a+=1;return[a,a+1,(i-e[a])/(e[a+1]-e[a])]}var wC=new Map,TC=new Set;function EC(e,t){wC.set(e,t),wC.size>32&&wC.delete(wC.keys().next().value)}var DC=e=>new TextDecoder(`latin1`).decode(e);function OC(e){if(!e?.bytes||TC.has(e.sha256))return;let t=wC.get(e.sha256);if(!t){try{t=xC(DC(e.bytes))}catch(t){if(!(t instanceof yC))throw t;TC.add(e.sha256);return}EC(e.sha256,t)}return t}var kC=e=>e.nodes.flatMap(t=>t.type===`light`?[Jy(e,t)]:[]),AC={key:{right:-.55,up:.75,back:1,intensity:2.4},fill:{right:.6,up:-.45,back:-.7,intensity:.8},ambient:.75};function jC(e,t,n){let r=AC[n],i=e=>t.right[e]*r.right+t.up[e]*r.up-t.forward[e]*r.back;e.position.set(i(0),i(1),i(2)),e.intensity=r.intensity}function MC(e){if(e.kind===`area`||eg(e.params))return 2;let t=eu(e.params,`decay`);return t===`inverse_square`?2:+(t===`inverse`)}function NC(e,t=`generic`){let n=Z(e.params,`multiplier`),r=eu(e.params,`units`);if(r===`lux`)return Z(e.params,`intensity`)*n;if(r===`candela`||r===`lumens`){let i=Z(e.params,`intensity`)*n,a=Xy[t];return(r===`candela`?i:i/tg(e.kind,e.params,OC(e.profile)?.flux))/(a*a)}let i=MC(e);return n*Math.PI*(i===0?1:Z(e.params,`decay_start`)**i)}var PC=e=>new W($l(e.params,`color`)).multiply(new W().setRGB(...xS(Z(e.params,`kelvin`)||6500),Ge));function FC(e,t=`generic`,n=!1){if(!Q(e.params,`on`))return;let r=new V(...e.transform.position);if(e.kind===`sun`){let t=hS(e.params),n=new oo(new W().setRGB(...t.color,Ge),t.lux*Z(e.params,`multiplier`));return n.position.copy(r),n.target=new pn,n.target.position.copy(r).sub(new V(...t.direction)),n.name=e.id,n}let i=PC(e),a=MC(e),o=NC(e,t),s;if(e.kind===`omni`||n&&OC(e.profile))s=new ro(i,o,0,a);else{let t=e.kind===`spot`?IC(e,i,o,a):e.kind===`area`?new to(i,o,0,Math.PI/2,1,a):new oo(i,o);t.target=new pn,t.target.position.copy(r).add(new V(0,0,-1).applyQuaternion(Wv(e.transform.rotation))),s=t}return s.position.copy(r),s.name=e.id,s}function IC(e,t,n,r){let i=Z(e.params,`falloff`),a=Math.min(Z(e.params,`hotspot`),i);return new to(t,n,0,i*Math.PI/360,1-a/i,r)}function LC(e,t=`generic`){let[n,r]=e.transform.scale,i=Z(e.params,`width`)*Z(e.params,`length`)*Math.abs(n*r);return PC(e).multiplyScalar(Q(e.params,`on`)?NC(e,t)/Math.max(i,1e-12):0)}function RC(e){return new so(e.environment.ambient,Math.PI)}var zC=e=>e.environment.sky&&e.environment.sky.light>0?e.environment.sky:void 0,BC=new WeakMap;function VC(e){let t=e.environment.hdri,n=t&&gC(t.image);if(t&&n)return{picture:n,turn:t.rotation*Math.PI/180,strength:t.strength};let r=kC(e).find(e=>e.kind===`sun`&&Q(e.params,`on`)&&Q(e.params,`sky`));if(!r)return;let i=BC.get(r.params);return i||(i=bS(r.params),BC.set(r.params,i)),{picture:i,turn:0,strength:1}}var HC=32,UC=16,WC=.1,GC=`
#if defined( USE_SHADOWMAP ) && defined( SHADOWMAP_TYPE_BASIC )
// Each pixel's taps turned at random, unlike its neighbours', so supersampling averages their error away rather than lining it up.
float softNoise( vec2 position ) { return fract( sin( dot( position, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 ); }
vec2 softDisc( int index, int count, float turn ) {
	float r = sqrt( ( float( index ) + 0.5 ) / float( count ) ), angle = float( index ) * 2.399963229728653 + turn;
	return vec2( cos( angle ), sin( angle ) ) * r;
}
float softShadow( sampler2D shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord ) {
	shadowCoord.xyz /= shadowCoord.w;
	shadowCoord.z += shadowBias;
	// How depth changes across the map at the receiver, so taps beside it compare at its slope (worked out before any return).
	vec3 dx = dFdx( shadowCoord.xyz ), dy = dFdy( shadowCoord.xyz );
	if ( shadowCoord.x < 0.0 || shadowCoord.x > 1.0 || shadowCoord.y < 0.0 || shadowCoord.y > 1.0 || shadowCoord.z > 1.0 ) return 1.0;
	float det = dx.x * dy.y - dx.y * dy.x;
	vec2 slope = abs( det ) > 1e-14 ? vec2( dy.y * dx.z - dx.y * dy.z, dx.x * dy.z - dy.x * dx.z ) / det : vec2( 0.0 );
	slope = clamp( slope, -2.0, 2.0 );
	float texel = 1.0 / shadowMapSize.x, turn = softNoise( gl_FragCoord.xy ) * PI2, radius = shadowRadius * texel;
	// A tap reads its texel's depth wherever in the texel it falls: allow the receiver's slope across half a texel each way.
	shadowCoord.z -= ( abs( slope.x ) + abs( slope.y ) ) * texel * 0.5;
	if ( shadowRadius < 0.0 ) {
		// The blockers' mean depth within the widest penumbra they could cast, which sets how far the shadow spreads.
		float size = - shadowRadius, search = clamp( size * shadowCoord.z, texel, ${WC} ), sum = 0.0, found = 0.0;
		for ( int i = 0; i < ${UC}; i ++ ) {
			vec2 offset = softDisc( i, ${UC}, turn ) * search;
			float depth = texture2D( shadowMap, shadowCoord.xy + offset ).r, behind = shadowCoord.z + dot( slope, offset ) - depth;
			// Only what lies near enough the way to the point to hide part of the light from it.
			if ( behind > 0.0 && length( offset ) <= size * behind ) { sum += depth; found += 1.0; }
		}
		if ( found == 0.0 ) return 1.0;
		radius = clamp( size * ( shadowCoord.z - sum / found ), texel, ${WC} );
	}
	float lit = 0.0;
	for ( int i = 0; i < ${HC}; i ++ ) {
		vec2 offset = softDisc( i, ${HC}, turn ) * radius;
		lit += step( shadowCoord.z + dot( slope, offset ), texture2D( shadowMap, shadowCoord.xy + offset ).r );
	}
	return mix( 1.0, lit / ${HC}.0, shadowIntensity );
}
/** A point's perspective depth in a cube map's face, its bias a share of its distance. */
float cubeDepth( vec3 point, float bias, float near, float far ) {
	vec3 away = abs( point );
	float depth = max( max( away.x, away.y ), away.z ) * ( 1.0 + bias );
	return far * ( depth - near ) / ( depth * ( far - near ) );
}
float softPointShadow( samplerCube shadowMap, vec2 shadowMapSize, float shadowIntensity, float shadowBias, float shadowRadius, vec4 shadowCoord, float shadowCameraNear, float shadowCameraFar ) {
	// The receiving surface round the point, from the light (worked out before any return), where each tap's way meets it.
	vec3 point = shadowCoord.xyz, surface = cross( dFdx( point ), dFdy( point ) ), away = abs( point );
	float depth = max( max( away.x, away.y ), away.z );
	if ( depth > shadowCameraFar || depth < shadowCameraNear ) return 1.0;
	float dp = cubeDepth( point, shadowBias, shadowCameraNear, shadowCameraFar ), reach = dot( surface, point );
	vec3 way = normalize( point ), side = normalize( cross( way, abs( way.y ) < 0.9 ? vec3( 0.0, 1.0, 0.0 ) : vec3( 1.0, 0.0, 0.0 ) ) ), up = cross( way, side );
	// A cube face spans 2 at a distance of 1.
	float texel = 2.0 / shadowMapSize.x, turn = softNoise( gl_FragCoord.xy ) * PI2, radius = shadowRadius * texel, allow = 0.0;
	// A tap reads its texel's depth wherever in the texel it falls: allow the receiver's depth change across a texel.
	for ( int k = 0; k < 2; k ++ ) {
		vec3 tap = way + ( k == 0 ? side : up ) * texel;
		float facing = dot( surface, tap );
		if ( facing * reach > 0.0 ) allow = max( allow, abs( cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - dp ) );
	}
	dp -= allow;
	if ( shadowRadius < 0.0 ) {
		float size = - shadowRadius, search = clamp( size * dp, texel, ${WC*2} ), sum = 0.0, found = 0.0;
		for ( int i = 0; i < ${UC}; i ++ ) {
			vec2 offset = softDisc( i, ${UC}, turn ) * search;
			vec3 tap = way + side * offset.x + up * offset.y;
			float facing = dot( surface, tap ), there = facing * reach > 0.0 ? cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - allow : dp;
			float blocker = textureCube( shadowMap, tap ).r;
			if ( blocker < there && length( offset ) <= size * ( there - blocker ) ) { sum += blocker; found += 1.0; }
		}
		if ( found == 0.0 ) return 1.0;
		radius = clamp( size * ( dp - sum / found ), texel, ${WC*2} );
	}
	float lit = 0.0;
	for ( int i = 0; i < ${HC}; i ++ ) {
		vec2 offset = softDisc( i, ${HC}, turn ) * radius;
		vec3 tap = way + side * offset.x + up * offset.y;
		float facing = dot( surface, tap ), there = facing * reach > 0.0 ? cubeDepth( tap * ( reach / facing ), shadowBias, shadowCameraNear, shadowCameraFar ) - allow : dp;
		lit += step( there, textureCube( shadowMap, tap ).r );
	}
	return mix( 1.0, lit / ${HC}.0, shadowIntensity );
}
#define getShadow softShadow
#define getPointShadow softPointShadow
#endif
`,KC=`getPointLightInfo( pointLight, geometryPosition, directLight );`,qC=`
#if NUM_POINT_LIGHTS > 0
uniform sampler2D shumbarkProfiles;
// Each point light's profile: its way down in the world and its place among the profiles (-1 for none), and its way across at 0°.
uniform vec4 shumbarkProfileDown[ NUM_POINT_LIGHTS ];
uniform vec3 shumbarkProfileZero[ NUM_POINT_LIGHTS ];
float shumbarkProfile( vec4 down, vec3 zero, vec3 away ) {
	float theta = acos( clamp( dot( away, down.xyz ), -1.0, 1.0 ) ), phi = atan( dot( away, cross( zero, down.xyz ) ), dot( away, zero ) + 1e-12 );
	vec2 at = vec2( theta / PI * 127.0 + 0.5, down.w * 65.0 + ( phi < 0.0 ? phi + PI2 : phi ) / PI2 * 64.0 + 0.5 );
	return texture2D( shumbarkProfiles, at / vec2( textureSize( shumbarkProfiles, 0 ) ) ).r;
}
#endif
`,JC=`
		if ( shumbarkProfileDown[ i ].w >= 0.0 ) directLight.color *= shumbarkProfile( shumbarkProfileDown[ i ], shumbarkProfileZero[ i ], normalize( ( vec4( geometryPosition - pointLight.position, 0.0 ) * viewMatrix ).xyz ) );`;function YC(e,t){e.onBeforeCompile=e=>{e.fragmentShader=e.fragmentShader.replace(`#include <shadowmap_pars_fragment>`,`#include <shadowmap_pars_fragment>\n${GC}`),t&&(Object.assign(e.uniforms,t),e.fragmentShader=e.fragmentShader.replace(`#include <lights_pars_begin>`,`#include <lights_pars_begin>\n${qC}`).replace(`#include <lights_fragment_begin>`,G.lights_fragment_begin.replace(KC,`${KC}${JC}`)))},e.customProgramCacheKey=()=>t?`shumbark-soft-profiled`:`shumbark-soft`}var XC=e=>[...e.filter(e=>e.castShadow),...e.filter(e=>!e.castShadow)];function ZC(e,t,n){if(!(t>0))return n;if(e instanceof oo){let n=e.shadow.camera;return-t*((n.far-n.near)/Math.max(n.right-n.left,1e-9))}if(!(e instanceof to||e instanceof ro))return n;let r=e.shadow.camera,i=e instanceof to?2*Math.tan(e.angle*e.shadow.focus):1;return-t*((r.far-r.near)/(r.near*r.far))/Math.max(i,1e-9)}var QC={omni:4096,other:8192},$C=128;function ew(e,t,n={}){let r=e?.params??{...Ql(B_),diffuse:`#${t.toString(16).padStart(6,`0`)}`},i=Y_(r),a=i.opacity<1,o=t=>e?n.textures?.channel(e,t):void 0,s=o(`diffuse`),c=o(`bump`),l=o(`normal`),u=o(`glossiness`),d=o(`metalness`),f=o(`self_illumination`),p=o(`opacity`),m=new W(s?16777215:i.color),{reflection:h,refraction:g}=i,_=g>0?i.ior:1.5,v=((_-1)/(_+1))**2,y=i.specularIntensity,b=y+(1-y)*h,x=v*y+(1-v*y)*h,S=h>0||g>0||i.metalness>0||d!==void 0,C=Math.max(m.r,m.g,m.b),w=C>0?m.clone().multiplyScalar(1/C):new W(16777215),T=Z(r,R_.normal.key)/100;return new Sa({color:m.clone().lerp(w,g).multiplyScalar(1-h*(1-i.metalness)),roughness:u?1:i.roughness,metalness:d?1:i.metalness,...u?{roughnessMap:u}:{},...d?{metalnessMap:d}:{},specularIntensity:b,specularColor:new W().setScalar(b>0?x/(v*b):1),emissive:f?new W(16777215):m.clone().multiplyScalar(i.emissive),...s?{map:s}:{},...f?{emissiveMap:f}:s&&i.emissive>0?{emissiveMap:s}:{},...c&&e?{bumpMap:c,bumpScale:NS(e)}:{},...l?{normalMap:l,normalScale:new B(T,Q(r,z_.key)?-T:T)}:{},...p?{alphaMap:p,alphaTest:i.opacity/2}:{},clearcoat:i.coat,clearcoatRoughness:i.coatRoughness,sheen:i.sheen,sheenColor:new W(i.sheenColor),sheenRoughness:i.sheenRoughness,...S&&n.environment?{envMap:n.environment}:{},transmission:g,ior:_,thickness:g>0?n.thickness??0:0,...g>0&&i.absorptionDepth>0?{attenuationColor:new W(i.absorptionColor),attenuationDistance:i.absorptionDepth}:{},opacity:i.opacity,transparent:a,depthWrite:!a,side:2})}function tw(e,t){let n=new wn,r=[],{sky:i,background:a,fog:o}=e.environment,s=VC(e),c=s?kS(s.picture,s.strength):1,l=s&&t.cubes!==!1?MS(s.picture,Math.min(512,Math.max(32,Math.round(s.picture.width/4))),s.turn,s.strength/c):i&&!s?ES(i,$C):DS(a);r.push(l);let u=t.orthographic?void 0:o;u&&(n.fog=u.type===`linear`?new Cn(u.color,u.near,u.far):new Sn(u.color,2/u.far));let d=t.frame.forward,f=u?new W(u.color):s?t.orthographic?new W().setRGB(...jS(s.picture,...d,s.turn),Ge).multiplyScalar(s.strength):l:i?t.orthographic?new W().setRGB(...aw(i,d[2]),We):l:new W(a);n.background=t.transparent?null:f,n.backgroundIntensity=c;let p=zC(e);(p||s)&&(n.environment=l,n.environmentIntensity=s?c:p.light/100);let m=new Map(e.materials.map(e=>[e.id,e])),h=[],g=[];for(let i of e.nodes){if(!e_(i)||i.hidden)continue;let a=Ox(e,i);if(!a)continue;let o=q_(i.material===void 0?void 0:m.get(i.material),m),u=PS(a,o.length),d=new Kr(u);d.matrixAutoUpdate=!1,d.matrix.copy(Wy(e,i.id));let f=new zn().setFromBufferAttribute(u.getAttribute(`position`)).applyMatrix4(d.matrix),p=f.getSize(new V),_=o.map(e=>{let n=ew(e,i.color,{...t.textures?{textures:t.textures}:{},...s?{}:{environment:l},thickness:Math.min(p.x,p.y,p.z)/2});return s&&e&&Y_(e.params).reflection>0&&Object.assign(n,{envMap:l,envMapIntensity:c}),n});d.material=_,g.push(..._),d.castShadow=d.receiveShadow=t.shadows,n.add(d),r.push(u,..._),o.some(e=>e&&Y_(e.params).reflection>0)&&h.push({mesh:d,box:f})}let _=ZS(e,new Set(e.nodes.filter(e_).map(e=>e.id))),v=new hr;_&&v.set(new V(..._.min).add(new V(..._.max)).multiplyScalar(.5),new V(..._.max).sub(new V(..._.min)).length()/2);let y=Math.max(v.radius,.001),b=kC(e);if(b.length>0||p||s){n.add(RC(e));for(let i of b){let a=FC(i,e.units,!0);if(a&&(n.add(a),(a instanceof to||a instanceof oo)&&n.add(a.target),t.shadows&&Q(i.params,`shadows`)&&sw(a,v.center,y,i.params,rw(i),t.maxShadowSize,t.shadowQuality),r.push(a),i.kind===`area`&&Q(i.params,`visible`))){let t=ow(i,e.units);n.add(t),r.push(t.geometry,t.material)}}}else{let e=new oo(16777215),r=new oo(16777215);jC(e,t.frame,`key`),jC(r,t.frame,`fill`),n.add(new so(16777215,AC.ambient),e,r)}let x=nw(n,b,r);for(let e of g)YC(e,x);return{scene:n,bounds:new hr(v.center,y),box:_?new zn(new V(..._.min),new V(..._.max)):new zn,reflective:h,behind:f,dispose:()=>{for(let e of r)e.dispose()}}}function nw(e,t,n){let r=new Map(t.map(e=>[e.id,e])),i=XC(e.children.filter(e=>e instanceof ro)),a=[],o=[],s=[];for(let e of i){let t=r.get(e.name),n=t&&(t.kind===`omni`||t.kind===`spot`)?OC(t.profile):void 0;if(!t||!n){o.push(new Ft(0,0,0,-1)),s.push(new V);continue}let i=Wv(t.transform.rotation),c=a.indexOf(n)>=0?a.indexOf(n):a.push(n)-1,l=new V(0,0,-1).applyQuaternion(i);o.push(new Ft(l.x,l.y,l.z,c)),s.push(new V(1,0,0).applyQuaternion(i))}if(a.length===0)return;let c=new Uint16Array(a.length*a[0].values.length);a.forEach((e,t)=>c.set(Array.from(e.values,e=>ir.toHalfFloat(e)),t*e.values.length));let l=new Yr(c,128,c.length/128,te,x);return l.minFilter=l.magFilter=d,l.needsUpdate=!0,n.push(l),{shumbarkProfiles:{value:l},shumbarkProfileDown:{value:o},shumbarkProfileZero:{value:s}}}function rw(e){if(e.kind===`sun`)return Math.tan(cS*Math.PI/360);if(e.kind===`directional`)return Math.tan(Z(e.params,`spread`)*Math.PI/360);if(e.kind!==`area`)return Z(e.params,`light_radius`);let[t,n]=e.transform.scale;return Math.sqrt(Z(e.params,`width`)*Z(e.params,`length`)*Math.abs(t*n)/Math.PI)}function iw(e,t){if(e.box.isEmpty()||e.reflective.length>0)return;let{min:n,max:r}=e.box,i=[0,1,2,3,4,5,6,7].map(e=>new V(e&1?r.x:n.x,e&2?r.y:n.y,e&4?r.z:n.z));t.updateMatrixWorld();let a=e=>-e.clone().applyMatrix4(t.matrixWorldInverse).z,o=Math.max(...i.map(a)),s=[[-1,-1],[1,-1],[1,1],[-1,1]].flatMap(([e,n])=>{let r=new V(e,n,-1).unproject(t),i=new V(e,n,1).unproject(t),[s,c]=[a(r),a(i)];return[r,r.clone().lerp(i,c>s?Math.min(1,Math.max(0,(o-s)/(c-s))):1)]});e.scene.traverse(e=>{if(!(e instanceof oo)||!e.castShadow)return;let t=e.shadow.camera;t.position.copy(e.position),t.lookAt(e.target.position),t.updateMatrixWorld();let n=e=>new zn().setFromPoints(e.map(e=>e.clone().applyMatrix4(t.matrixWorldInverse))),r=n(i),a=n(s),[o,c,l,u]=[Math.max(r.min.x,a.min.x),Math.min(r.max.x,a.max.x),Math.max(r.min.y,a.min.y),Math.min(r.max.y,a.max.y)];if(!(c>o&&u>l))return;let d=Math.max(c-o,u-l)*.02;Object.assign(t,{left:o-d,right:c+d,bottom:l-d,top:u+d}),t.updateProjectionMatrix(),cw(e,Number(e.userData.shadowSize??0),Number(e.userData.sampleRange??0),0)})}var aw=(e,t)=>wS(e,t).map(e=>e/255);function ow(e,t){let n=new Kr(new ua(Z(e.params,`width`),Z(e.params,`length`)),new Pr({color:LC(e,t),side:1}));return n.matrixAutoUpdate=!1,n.matrix.copy(qv(e.transform)),n.userData.panel=!0,n}function sw(e,t,n,r,i,a=1/0,o=1){if(!(e instanceof oo||e instanceof to||e instanceof ro))return;e.castShadow=!0;let s=e.shadow,c=Z(r,`shadow_map_size`)||2048,l=o>1?Math.min(c*o,Math.max(c,e instanceof ro?QC.omni:QC.other)):c*o,u=Math.min(Math.max(128,Math.round(l)),a);s.mapSize.set(u,u);let d=Z(r,`sample_range`);if(e instanceof oo){let r=e.target.position.clone().sub(e.position).normalize();e.position.copy(t).addScaledVector(r,-n*2),e.target.position.copy(t);let a=s.camera;Object.assign(a,{left:-n,right:n,top:n,bottom:-n,near:n*.5,far:n*3.5}),a.updateProjectionMatrix(),cw(e,i,d,0);return}let f=t.clone().sub(e.position),p=f.length(),m=(p-n)/Math.sqrt(3);if(e instanceof to){let t=e.target.position.clone().sub(e.position).normalize().dot(f);if(m=t-n,e.angle>=Math.PI/2){let r=p>0?Math.acos(Math.min(1,Math.max(-1,t/p))):0;e.shadow.focus=Math.min(.9,(r+(p>n?Math.asin(n/p):Math.PI/2))/e.angle)}}let h=s.camera;h.near=Math.max(n*.002,m),h.far=p+n,h.updateProjectionMatrix(),cw(e,i,d,Math.max(p,n))}function cw(e,t,n,r){Object.assign(e.userData,{shadowSize:t,sampleRange:n});let i=e.shadow,a=i.camera,o=i.mapSize.x;if(i.radius=ZC(e,t,n),a instanceof io){let e=(a.right-a.left)/o;i.normalBias=e,i.bias=-.5*e/(a.far-a.near);return}let s=a,c=Math.max(r,s.near),l=(e instanceof to?2*c*Math.tan(e.angle*e.shadow.focus):2*c)/o;i.normalBias=l,i.bias=e instanceof ro?-1/o:-.5*l*s.near*s.far/((s.far-s.near)*c*c)}var lw=1024,uw=8,dw=15*Math.PI/180/eC,fw=1.25,pw=1.08,mw=14277081,hw={none:1,neutral:7,agx:6,filmic:4};function gw(e){return rC(e)||(e.button===0?e.shiftKey?`pan`:`orbit`:e.button===2?`zoom`:void 0)}function _w(e){return ZS(e,new Set(e.nodes.filter(e_).map(e=>e.id)))??ZS(e)}function vw(e,t,n){let r=_w(e);if(!r||t.kind!==`perspective`)return t;let{min:i,max:a}=r,o=[(i[0]+a[0])/2,(i[1]+a[1])/2,(i[2]+a[2])/2],{right:s,up:c,forward:l}=eS({...t,target:o}),u=Math.tan(t.fov/2*Math.PI/180),d=u*(Number.isFinite(n)&&n>0?n:1),f=0;for(let e=0;e<8;e+=1){let t=[(e&1?a[0]:i[0])-o[0],(e&2?a[1]:i[1])-o[1],(e&4?a[2]:i[2])-o[2]],n=e=>t[0]*e[0]+t[1]*e[1]+t[2]*e[2];f=Math.max(f,Math.max(Math.abs(n(s))/d,Math.abs(n(c))/u)-n(l))}return f>0?{...t,target:o,distance:f*pw}:{...t,target:o}}function yw(e,t){let n=e.nodes.find(e=>e.type===`camera`&&!e.hidden);return n?sS(Jy(e,n),t):vw(e,Qx(`perspective`,e.grid),t)}function bw(e){let t=new wn;t.background=new W(e.environment.background);let n=new ii({color:mw}),r=[];for(let i of e.nodes){if(!e_(i)||i.hidden)continue;let a=ZS(e,new Set([i.id]));if(!a)continue;let{min:o,max:s}=a,c=new xi(Math.max(s[0]-o[0],1e-6),Math.max(s[1]-o[1],1e-6),Math.max(s[2]-o[2],1e-6)),l=new Ei(c);c.dispose(),r.push(l);let u=new gi(l,n);u.position.set((o[0]+s[0])/2,(o[1]+s[1])/2,(o[2]+s[2])/2),t.add(u)}return{scene:t,dispose:()=>{for(let e of r)e.dispose();n.dispose()}}}var xw=()=>new Promise(e=>{setTimeout(e,0)}),Sw=e=>{typeof requestAnimationFrame==`function`?requestAnimationFrame(()=>e()):setTimeout(e,16)},Cw=e=>e>=1e6?`${(e/1e6).toFixed(1)} million`:e.toLocaleString(`en-US`),ww=class{#e;#t=document.createElement(`canvas`);#n=document.createElement(`p`);#r;#i=[];#a;#o;#s;#c;#l;#u;#d;#f=[];#p;#m={width:1,height:1};#h=!1;#g=!1;#_=!0;#v=!1;#y=!1;draws=0;constructor(e,t={}){this.#e=e,this.#r=t,Object.assign(e.style,{position:`relative`,width:`100%`,height:`100%`,overflow:`hidden`,background:`#1e1f22`});let n=this.#t;Object.assign(n.style,{display:`block`,width:`100%`,height:`100%`,outline:`none`,touchAction:`none`}),n.tabIndex=0,n.setAttribute(`role`,`application`),n.setAttribute(`aria-roledescription`,`3D preview`);let r=this.#n;if(r.setAttribute(`role`,`status`),Object.assign(r.style,{position:`absolute`,left:`8px`,bottom:`8px`,margin:`0`,maxWidth:`calc(100% - 16px)`,padding:`3px 8px`,borderRadius:`6px`,font:`12px/1.4 system-ui, sans-serif`,color:`#f2f2f2`,background:`rgb(16 16 20 / 0.72)`,pointerEvents:`none`}),r.hidden=!0,e.append(n,r),this.#R(n,`pointerdown`,this.#k),this.#R(n,`pointermove`,this.#A),this.#R(n,`pointerup`,this.#j),this.#R(n,`pointercancel`,this.#j),this.#R(n,`wheel`,this.#M,{passive:!1}),this.#R(n,`dblclick`,this.#N),this.#R(n,`keydown`,this.#P),this.#R(n,`contextmenu`,e=>e.preventDefault()),this.#R(n,`focus`,()=>{n.style.boxShadow=`inset 0 0 0 2px #5b9cff`}),this.#R(n,`blur`,()=>{n.style.boxShadow=`none`}),this.#R(n,`webglcontextlost`,()=>this.#F()),this.#R(document,`visibilitychange`,()=>{document.visibilityState===`visible`&&this.#g&&this.requestDraw()}),typeof ResizeObserver==`function`){let t=new ResizeObserver(()=>this.#w());t.observe(e),this.#i.push(()=>t.disconnect())}if(typeof IntersectionObserver==`function`){let e=new IntersectionObserver(e=>{this.#_=e.some(e=>e.isIntersecting),this.#_&&this.#g&&this.requestDraw()});e.observe(n),this.#i.push(()=>e.disconnect())}}get canvas(){return this.#t}get view(){return this.#u}get status(){return this.#n.hidden?``:this.#n.textContent??``}async show(e,t){if(this.#t.setAttribute(`aria-label`,`${t} in 3D. Drag to turn, Shift-drag to move, click and scroll to zoom, double-click to fit.`),e.size>16777216){this.fail(`The file is larger than a card previews (16 MiB).`);return}this.#L(`Opening ${t}...`);try{let{scene:t}=await ax(e,new Ux);if(this.#y)return;let n=Lg(t,t.time.start),r=await this.#b(n);if(this.#y)return;let i=this.#S();if(!i)return;this.#w();let a=yw(n,this.#T());if(r>(this.#r.faceBudget??2e6))this.#s=bw(n),this.#L(`Simplified preview: ${Cw(r)} faces`);else{let e=new qx({size:512,anisotropy:Math.min(4,i.capabilities.getMaxAnisotropy()),onReady:()=>this.requestDraw()});this.#c=e;for(let t of n.materials)for(let n of D_)e.channel(t,n);if(await e.ready(),this.#y)return;this.#o=this.#x(n,a,i,e),this.#s=this.#o,this.#L(``)}this.#l=n,this.#u=a,this.requestDraw()}catch(e){this.fail(e instanceof ix?e.message:`The scene could not be shown.`)}}fail(e){this.#I(),this.#L(e)}requestDraw(){this.#h||this.#y||this.#v||(this.#h=!0,(this.#r.schedule??Sw)(()=>{this.#h=!1,this.#C()}))}dispose(){if(!this.#y){this.#y=!0;for(let e of this.#i.splice(0))e();this.#I(),this.#t.remove(),this.#n.remove()}}async#b(e){let t=0,n=performance.now();for(let r of e.nodes){if(!e_(r)||r.hidden)continue;let i=Ox(e,r);if(i&&(t+=cu(i)),performance.now()-n>uw){if(await xw(),this.#y)return t;n=performance.now()}}return t}#x(e,t,n,r){let i=tw(e,{shadows:e.render.shadows,frame:eS(t),orthographic:!1,transparent:!1,maxShadowSize:lw,shadowQuality:1,textures:r}),a=!1;return i.scene.traverse(e=>{let t=e;!t.isLight||!t.castShadow||(a&&(t.castShadow=!1),a=!0)}),this.#f=i.scene.children.filter(e=>e instanceof oo&&e.name===``),n.shadowMap.enabled=e.render.shadows&&a,n.shadowMap.type=0,n.toneMapping=hw[e.render.toneMapping],n.toneMappingExposure=_b(e.render),i}#S(){if(this.#a)return this.#a;try{this.#a=this.#r.createRenderer?.(this.#t)??new Hl({canvas:this.#t,antialias:!0,alpha:!1,powerPreference:`low-power`})}catch{this.fail(`This browser could not draw the scene in 3D.`);return}return this.#a}#C(){let e=this.#a,t=this.#s,n=this.#u;if(!e||!t||!n||this.#y||this.#v)return;if(!this.#_||document.visibilityState===`hidden`){this.#g=!0;return}let r=this.#o,i=r?r.bounds.center.length()+r.bounds.radius:0,{camera:a,frame:o}=nS(n,this.#T(),i,this.#d);this.#d=a,this.#f[0]&&jC(this.#f[0],o,`key`),this.#f[1]&&jC(this.#f[1],o,`fill`),r&&e.shadowMap.enabled&&iw(r,a),e.render(t.scene,a),this.#g=!1,this.draws+=1}#w(){let e=this.#e.getBoundingClientRect();this.#m={width:Math.max(1,Math.round(e.width)),height:Math.max(1,Math.round(e.height))},this.#a&&(this.#a.setPixelRatio(Math.min(globalThis.devicePixelRatio||1,2)),this.#a.setSize(this.#m.width,this.#m.height,!1),this.requestDraw())}#T(){return this.#m.width/this.#m.height}#E(e){this.#u=e,this.requestDraw()}#D(e){let t=this.#t.getBoundingClientRect();return{x:(e.clientX-t.left)/Math.max(1,t.width)*2-1,y:1-(e.clientY-t.top)/Math.max(1,t.height)*2}}#O(e,t,n,r){let i=this.#u;i&&this.#E(e===`orbit`?cC(i,t,n):e===`pan`?sC(i,t,n,this.#m.height):oC(i,iC(t,n),this.#D(r),this.#T()))}#k=e=>{let t=gw(e);!this.#u||!t||(e.preventDefault(),this.#t.focus({preventScroll:!0}),this.#t.setPointerCapture?.(e.pointerId),this.#p={id:e.pointerId,mode:t,x:e.clientX,y:e.clientY})};#A=e=>{let t=this.#p;if(!t||t.id!==e.pointerId)return;let n=e.clientX-t.x,r=e.clientY-t.y;t.x=e.clientX,t.y=e.clientY,(n!==0||r!==0)&&this.#O(t.mode,n,r,e)};#j=e=>{this.#p?.id===e.pointerId&&(this.#p=void 0)};#M=e=>{let t=this.#u;!t||!document.hasFocus()||document.activeElement!==this.#t||(e.preventDefault(),this.#E(oC(t,aC(e.deltaY,e.deltaMode),this.#D(e),this.#T())))};#N=()=>{this.#l&&this.#u&&this.#E(vw(this.#l,this.#u,this.#T()))};#P=e=>{let t=this.#u;if(!t||e.altKey||e.ctrlKey||e.metaKey)return;let n={ArrowLeft:[-dw,0],ArrowRight:[dw,0],ArrowUp:[0,-dw],ArrowDown:[0,dw]}[e.key],r={x:0,y:0};if(n)this.#E(cC(t,n[0],n[1]));else if(e.key===`+`||e.key===`=`)this.#E(oC(t,1/fw,r,this.#T()));else if(e.key===`-`||e.key===`_`)this.#E(oC(t,fw,r,this.#T()));else if(e.key===`Home`)this.#N();else if(e.key===`Escape`)this.#t.blur();else return;e.preventDefault()};#F(){this.#v=!0,this.#L(`3D is unavailable: the graphics card stopped this preview.`)}#I(){this.#s?.dispose(),this.#s=void 0,this.#o=void 0,this.#c?.dispose(),this.#c=void 0,this.#f=[];let e=this.#a;this.#a=void 0,e&&(e.dispose(),e.forceContextLoss())}#L(e){this.#n.textContent=e,this.#n.hidden=!e}#R(e,t,n,r){let i=n;e.addEventListener(t,i,r),this.#i.push(()=>e.removeEventListener(t,i,r))}};for(let e of[document.documentElement,document.body])Object.assign(e.style,{margin:`0`,height:`100%`,overflow:`hidden`});var Tw=new ww(document.getElementById(`branespace-plugin-root`)??document.body.appendChild(document.createElement(`div`)));(async()=>{let t=await i(e());if(!t){Tw.fail(`This preview needs a newer Branespace.`);return}try{let e=await n(t);await Tw.show(e.blob,e.name)}catch(e){Tw.fail(e instanceof Error&&e.message?e.message:`The scene could not be shown.`)}})()})();