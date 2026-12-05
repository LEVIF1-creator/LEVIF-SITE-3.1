import {setup} from '../lib/runtime.mjs';
const app=setup();
export default {fetch:request=>app.download(request)};
