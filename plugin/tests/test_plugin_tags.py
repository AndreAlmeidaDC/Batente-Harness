# TRACE: 008-alta-coesao-baixo-acoplamento | item 28 plugin_tags XSS | sha256:9c75b9a1
"""Item 28: os filtros de JSON do plugin não devolvem HTML confiável.

``to_json`` era ``mark_safe`` e ia direto para o HTML (contexto ``<pre>``) —
conteúdo de auditoria com ``</pre><script>`` virava XSS. A saída agora é
texto comum e o autoescape do template cuida da renderização.
"""

from django.template import Context, Template
from django.utils.safestring import SafeString

from plugin.templatetags.plugin_tags import to_json, to_json_compact


def test_filtros_nao_devolvem_mark_safe():
    payload = {"nota": "</pre><script>alert(1)</script>"}
    assert not isinstance(to_json(payload), SafeString)
    assert not isinstance(to_json_compact(payload), SafeString)


def test_to_json_renderizado_fica_escapado():
    template = Template("{% load plugin_tags %}{{ v|to_json }}")
    html = template.render(Context({"v": {"nota": "</pre><script>alert(1)</script>"}}))
    assert "<script>alert(1)" not in html
    assert "&lt;script&gt;" in html


def test_to_json_compact_renderizado_fica_escapado():
    template = Template("{% load plugin_tags %}{{ v|to_json_compact }}")
    html = template.render(Context({"v": {"nota": "<img src=x onerror=y>"}}))
    assert "<img src=x" not in html
    assert "&lt;img" in html
