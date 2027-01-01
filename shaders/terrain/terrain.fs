#version 330

in vec3 worldPos;
in vec3 worldNormal;
in vec4 vColor;
in vec2 vTexCoord;

uniform vec3 sunDir;
uniform vec3 sunColor;
uniform vec3 ambientColor;
uniform vec3 fogColor;
uniform float fogDensity;
uniform vec3 camPos;
uniform float vertExag;
uniform float elevMin;
uniform float elevScale;
uniform float renderModeF;
uniform float timeVal;
uniform float enableSnow;
uniform float enableFog;
uniform float enableTonemap;
uniform float detailLevel;
uniform float dawnFactor;
uniform vec3 scatterBase;
uniform vec3 glowColor;

out vec4 finalColor;

float hash21(vec2 p) {
    vec3 p3 = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973));
    p3 += dot(p3, p3.yzx + 33.33);
    return fract((p3.x + p3.y) * p3.z);
}

float valueNoise(vec2 p) {
    vec2 i = floor(p);
    vec2 f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = hash21(i);
    float b = hash21(i + vec2(1.0, 0.0));
    float c = hash21(i + vec2(0.0, 1.0));
    float d = hash21(i + vec2(1.0, 1.0));
    return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

void main() {
    vec3 N = normalize(worldNormal);
    float elev = elevMin + worldPos.y * elevScale;
    // Shade the displayed mesh, but classify surfaces using unexaggerated slope.
    float slope = normalize(vec3(N.x, N.y * vertExag, N.z)).y;
    float dist = length(worldPos - camPos);
    int renderMode = int(renderModeF + 0.5);

    if (renderMode == 7) {
        finalColor = vec4(vec3(0.5), 1.0);
        return;
    }
    if (renderMode == 8) {
        float NdL = max(dot(N, sunDir), 0.0);
        finalColor = vec4(vec3(0.15 + NdL * 0.75), 1.0);
        return;
    }
    if (renderMode == 9) {
        float t = clamp((elev - 500.0) / 7500.0, 0.0, 1.0);
        vec3 lo = vec3(0.0, 0.3, 0.0);
        vec3 mid = vec3(0.6, 0.4, 0.1);
        vec3 hi = vec3(1.0, 1.0, 1.0);
        vec3 col = t < 0.5 ? mix(lo, mid, t * 2.0) : mix(mid, hi, (t - 0.5) * 2.0);
        finalColor = vec4(col, 1.0);
        return;
    }

    // Anchor the colour breakup to terrain coordinates, independent of camera and relief.
    vec2 ground = worldPos.xz;
    float n1 = valueNoise(ground * 0.045);
    float n2 = valueNoise(ground * 0.29 + 73.0);
    vec2 detailUV = ground * 1.35 + vec2(0.0, elev * 0.012);
    float footprint = max(length(dFdx(detailUV)), length(dFdy(detailUV)));
    float grain = (valueNoise(detailUV) - 0.5) * (1.0 - smoothstep(0.28, 0.85, footprint));
    float zone = elev + (n1 - 0.5) * 420.0;
    float forestT = smoothstep(2000.0, 3000.0, zone);
    float alpineT = smoothstep(3000.0, 3800.0, zone);
    float rockT = smoothstep(3500.0, 4500.0, zone);

    vec3 forest = mix(vec3(0.026, 0.058, 0.045), vec3(0.085, 0.119, 0.061), n1);
    vec3 alpine = mix(vec3(0.18, 0.132, 0.073), vec3(0.10, 0.125, 0.068), n2);
    vec3 rock = mix(vec3(0.069, 0.076, 0.098), vec3(0.27, 0.239, 0.223),
                    clamp(0.65 * n1 + 0.35 * n2 + grain * 0.40, 0.0, 1.0));
    float cliff = 1.0 - smoothstep(0.42, 0.78, slope);
    vec3 baseColor = mix(forest, alpine, forestT);
    baseColor = mix(baseColor, rock, max(cliff, mix(alpineT, rockT, 0.65)));

    // Illustrative snow line in metres. Steep faces shed snow even near summits.
    float drift = (n2 - 0.5) * 640.0 + grain * 320.0;
    float cold = smoothstep(4070.0, 5080.0, zone + drift);
    float retention = smoothstep(0.48, 0.79, slope + drift * 0.00031
                                  + 0.09 * smoothstep(5100.0, 7100.0, elev));
    float snowCoverage = cold * retention;
    vec3 snowColor = vec3(0.90, 0.94, 1.0);

    float snowActive = snowCoverage * step(0.5, enableSnow);
    vec3 shadeN = N;
    if ((renderMode == 0 || renderMode == 1) && detailLevel > 0.5) {
        float stone = max(cliff, mix(alpineT, rockT, 0.65));
        float mottling = grain * 0.64;

        if (detailLevel > 1.5) {
            vec3 m = vec3(ground.x * (elevScale * vertExag), elev,
                          ground.y * (elevScale * vertExag));
            vec3 physicalN = normalize(vec3(N.x, N.y * vertExag, N.z));
            vec3 w = physicalN * physicalN;
            w *= w;
            w /= dot(w, vec3(1.0));
            float pixel = max(length(dFdx(m)), length(dFdy(m)));
            vec3 q = m / 19.0;
            q.y = 2.4 * q.y + 0.36 * q.x - 0.21 * q.z + n2;
            float relief = dot(w, vec3(valueNoise(q.zy + 31.0),
                                       valueNoise(q.xz), valueNoise(q.xy + 9.0))) - 0.5;
            float fade = 1.0 - smoothstep(2.0, 10.0, pixel);
            float fine = valueNoise(vec2(m.x + 0.53*m.y, m.z - 0.72*m.y) / 3.8) - 0.5;
            float fineFade = 1.0 - smoothstep(0.7, 2.6, pixel);
            mottling += relief * fade + fine * fineFade * 0.55;

            vec3 dx = dFdx(m), dy = dFdy(m);
            vec3 r1 = cross(dy, physicalN), r2 = cross(physicalN, dx);
            float det = dot(dx, r1);
            vec2 dh = vec2(dFdx(relief), dFdy(relief)) * (2.15 * fade)
                    + vec2(dFdx(fine), dFdy(fine)) * (0.36 * fineFade);
            dh *= mix(0.80, 1.45, stone) * mix(1.0, 0.32, snowActive);
            vec3 grad = (dh.x * r1 + dh.y * r2) * sign(det) / max(abs(det), 0.00001);
            vec3 perturbed = physicalN - grad * min(1.0, 0.48 / max(length(grad), 0.00001));
            shadeN = normalize(vec3(perturbed.x, perturbed.y / vertExag, perturbed.z));
        }

        float soil = smoothstep(0.27, 0.80, mottling + 0.42 * (n2 - 0.5));
        baseColor = mix(baseColor, vec3(0.119, 0.099, 0.062), soil * (1.0 - stone) * 0.52);
        baseColor *= clamp(1.12 + 0.74 * mottling + 0.28 * (n2 - 0.5), 0.49, 1.84);
        snowColor *= clamp(0.94 + 0.13 * mottling, 0.81, 1.0);
    }
    vec3 albedo = mix(baseColor, snowColor, snowActive);

    if (renderMode == 1) { finalColor = vec4(sqrt(albedo), 1.0); return; }
    if (renderMode == 2) { finalColor = vec4(N * 0.5 + 0.5, 1.0); return; }
    if (renderMode == 3) { finalColor = vec4(vec3(snowActive), 1.0); return; }
    if (renderMode == 4) {
        vec3 land = mix(vec3(0.1, 0.6, 0.1), vec3(0.6, 0.6, 0.1), forestT);
        land = mix(land, vec3(0.5, 0.3, 0.1), alpineT);
        land = mix(land, vec3(0.5), max(rockT, cliff));
        finalColor = vec4(mix(land, vec3(1.0), snowActive), 1.0);
        return;
    }
    float NdotL = max(dot(N, sunDir), 0.0);
    if (renderMode == 5) { finalColor = vec4(vec3(NdotL), 1.0); return; }

    // Increase extinction in low valleys and keep the nearest ridge clear.
    float avgElev = elevMin + (worldPos.y + camPos.y) * 0.5 * elevScale;
    float valley = 1.0 - smoothstep(900.0, 5700.0, avgElev);
    float opticalDepth = fogDensity * max(dist - 18.0, 0.0) * mix(0.50, 2.55, valley);
    float fogF = enableFog > 0.5 ? min(0.92, 1.0 - exp(-opticalDepth)) : 0.0;
    if (renderMode == 6) { finalColor = vec4(vec3(fogF), 1.0); return; }

    vec3 ambient = ambientColor * mix(vec3(0.19, 0.22, 0.27),
                                     vec3(0.58, 0.68, 0.88), clamp(N.y, 0.0, 1.0));
    // Cool diffuse sky fill for shaded foothills. Keep summit highlights intact.
    ambient += vec3(0.115, 0.145, 0.185) * (1.0 - snowActive)
               * (0.48 + 0.52 * max(N.y, 0.0)) * (1.0 - 0.72 * NdotL);
    float direct = max(dot(shadeN, sunDir), 0.0);
    vec3 litColor = albedo * (ambient + 1.42 * sunColor * direct);

    if (snowActive > 0.1) {
        vec3 V = normalize(camPos - worldPos);
        vec3 H = normalize(sunDir + V);
        float specPow = max(dot(shadeN, H), 0.0);
        specPow *= specPow; specPow *= specPow;
        specPow *= specPow; specPow *= specPow;
        specPow *= specPow;
        litColor += sunColor * specPow * snowActive * 0.06;
    }

    vec3 viewDir = (worldPos - camPos) / max(dist, 0.0001);
    float forward = max(dot(viewDir, sunDir), 0.0);
    float halo = forward * forward * forward;
    float lowAir = 1.0 - smoothstep(1550.0, 4700.0, elev);
    float layer = smoothstep(24.0, 260.0, dist);
    float air = fogF * (0.58 + 0.52 * dawnFactor);
    air = min(0.92, air * (1.0 + layer * (0.22 + 0.55 * lowAir)));
    vec3 scatter = mix(scatterBase, glowColor, halo * halo * 0.80);
    litColor *= mix(vec3(1.0), vec3(1.15, 0.96, 0.85), dawnFactor * NdotL);
    litColor = mix(litColor, scatter, air);

    if (enableTonemap > 0.5) {
        vec3 x = litColor * 0.9;
        litColor = clamp(
            (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14),
            0.0, 1.0
        );
    }

    litColor = sqrt(litColor);

    finalColor = vec4(litColor, 1.0);
}
