#!/usr/bin/env bash
# Zamanlayıcı: .github/workflows/zamanlayici.yml her 30 dakikada bir bunu çalıştırır.
# Görev tablosu .github/zamanlayici.txt: her satır "dosya  aralik_dk  [UTC_saatler  [dakika  [haftanin_gunleri]]]".
#  - Saat verilmemişse: son başarılı çalışma aralik_dk'dan eskiyse başlatır (ör. saatlik ölçüm).
#  - Saat verilmişse: o saatlerin dakikasından sonraki 60 dakikalık pencerede bir kez başlatır; pencere kaçtıysa
#    son başarılı çalışma aralik_dk'dan eskiyse yine başlatır (kaçan çalışmayı yakalama).
# Süren (bitmemiş) çalışması olan iş akışı yeniden başlatılmaz. GITHUB_TOKEN ile workflow_dispatch başlatılabilir.
set -u
REPO="${GITHUB_REPOSITORY:?}"
simdi=$(date -u +%s)
gun=$(date -u +%u)   # 1=Pazartesi … 7=Pazar
sorun=0

yas_dk() {
  local t
  t=$(gh api "repos/$REPO/actions/workflows/$1/runs?${2-status=success&}per_page=1" --jq '.workflow_runs[0].created_at // empty' </dev/null) || return 1
  if [ -z "$t" ]; then echo 999999; else echo $(( (simdi - $(date -u -d "$t" +%s)) / 60 )); fi
}
suren() { gh api "repos/$REPO/actions/workflows/$1/runs?per_page=10" --jq '[.workflow_runs[]|select(.status!="completed")]|length' </dev/null; }

pencerede() { # $1 saatler (virgüllü), $2 dakika → bu an slotun 0–59 dk sonrasındaysa slotun kaç dk önce olduğunu yazar
  local s bas
  IFS=',' read -ra ss <<< "$1"
  for s in "${ss[@]}"; do
    bas=$(date -u -d "$(date -u +%F) $s:$2" +%s)
    [ "$bas" -gt "$simdi" ] && bas=$((bas - 86400))
    if [ $((simdi - bas)) -lt 3600 ]; then echo $(((simdi - bas) / 60)); return 0; fi
  done
  return 1
}

while read -r dosya aralik saatler dakika gunler; do
  case "$dosya" in ''|\#*) continue ;; esac
  yas=$(yas_dk "$dosya") || { echo "::warning::$dosya: çalışma geçmişi okunamadı"; sorun=1; continue; }
  acik=$(suren "$dosya")
  son=$(yas_dk "$dosya" "") || son=0   # herhangi bir sonuçla son çalışma
  neden=""
  if [ -z "${saatler:-}" ]; then
    [ "$yas" -ge "$aralik" ] && neden="son başarılı $yas dk önce (aralık $aralik dk)"
  else
    if [ -n "${gunler:-}" ] && [[ ",$gunler," != *",$gun,"* ]]; then
      :
    elif once=$(pencerede "$saatler" "${dakika:-0}") && [ "$yas" -gt "$once" ]; then
      neden="zamanı geldi ($once dk önce), son başarılı $yas dk önce"
    fi
    # Kaçan çalışmayı yakalama: başarısız çalışma arka arkaya tekrarlanmasın diye son denemeden 60 dk geçmiş olmalı
    if [ -z "$neden" ] && [ "$yas" -ge "$aralik" ] && [ "$son" -ge 60 ] && { [ -z "${gunler:-}" ] || [[ ",$gunler," == *",$gun,"* ]]; }; then
      neden="kaçan çalışma: son başarılı $yas dk önce (en fazla $aralik dk)"
    fi
  fi
  if [ -z "$neden" ]; then echo "$dosya: bekliyor (son başarılı $yas dk önce)"; continue; fi
  if [ "$acik" != "0" ]; then echo "$dosya: $neden, ama süren çalışma var"; continue; fi
  if gh workflow run "$dosya" --ref main -R "$REPO" </dev/null; then
    echo "$dosya: BAŞLATILDI — $neden"; echo "- $dosya başlatıldı: $neden" >> "${GITHUB_STEP_SUMMARY:-/dev/null}"
  else
    echo "::error::$dosya başlatılamadı"; sorun=1
  fi
done < .github/zamanlayici.txt
exit $sorun
