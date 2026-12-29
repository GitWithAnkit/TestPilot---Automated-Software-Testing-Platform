from django.http import JsonResponse
def shop(request):
    return JsonResponse({"items": []})
