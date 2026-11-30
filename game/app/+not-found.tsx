// Static hosting opens the build as …/app/index.html (LIFF). Unknown paths show the home tab WITHOUT changing the URL:
// a URL like /zh-TW/app/ has no file behind it, so a reload or a LINE login coming back there would be a 404.
import Home from './index';
export default function NotFound() { return <Home />; }
