import { MeshLink } from 'capacitor-meshlink';

window.testEcho = () => {
    const inputValue = document.getElementById("echoInput").value;
    MeshLink.echo({ value: inputValue })
}
