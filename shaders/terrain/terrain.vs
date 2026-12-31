#version 330

in vec3 vertexPosition;
in vec3 vertexNormal;
in vec4 vertexColor;
in vec2 vertexTexCoord;

uniform mat4 mvp;
uniform mat4 matModel;
uniform float vertExag;

out vec3 worldPos;
out vec3 worldNormal;
out vec4 vColor;
out vec2 vTexCoord;

void main() {
    vec3 pos = vertexPosition;
    pos.y *= vertExag;

    vec4 wp = matModel * vec4(pos, 1.0);
    worldPos = wp.xyz;

    vec3 n = vertexNormal;
    n.y /= vertExag;
    worldNormal = normalize(mat3(matModel) * n);

    vColor = vertexColor;
    vTexCoord = vertexTexCoord;
    gl_Position = mvp * vec4(pos, 1.0);
}
