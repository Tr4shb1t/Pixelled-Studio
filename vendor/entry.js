import {pbkdf2Async} from '@noble/hashes/pbkdf2';
import {sha256} from '@noble/hashes/sha256';
import {bytesToHex} from '@noble/hashes/utils';
window.deriveDisplay=async(password,salt)=>bytesToHex(await pbkdf2Async(sha256,password,salt,{c:600000,dkLen:32,asyncTick:20}));
