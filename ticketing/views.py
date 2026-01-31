from django.contrib.auth.decorators import login_required
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import render

# Create your views here.
from django.urls import reverse

from ticketing.forms import ShowTimeSearchForm, YouTubeTranscriptForm
from ticketing.models import Movie, Cinema, ShowTime, Ticket
from ticketing.youtube_transcripts import (
    YouTubeTranscriptError,
    fetch_transcript_text,
)


def home_page(request):
    movies = Movie.objects.order_by('-year').all()[:5]
    cinemas = Cinema.objects.all()
    context = {
        'movies': movies,
        'cinemas': cinemas,
    }
    return render(request, 'ticketing/homePage.html', context)


def movie_list(request):
    movies = Movie.objects.all()
    context = {
        'movies': movies
    }
    return render(request, 'ticketing/movie_list.html', context)


def cinema_list(request):
    cinemas = Cinema.objects.all()
    context = {
        'cinemas': cinemas
    }
    return render(request, 'ticketing/cinema_list.html', context)


def movie_details(request, movie_id):
    movie = Movie.objects.get(pk=movie_id)
    context = {
        'movie': movie
    }
    return render(request, 'ticketing/movie_details.html', context)


def cinema_details(request, cinema_id):
    cinema = Cinema.objects.get(pk=cinema_id)
    context = {
        'cinema': cinema
    }
    return render(request, 'ticketing/cinema_details.html', context)


def showtime_list(request):
    showtimes = ShowTime.objects.all()
    search_form = ShowTimeSearchForm(request.GET)
    if search_form.is_valid():
        showtimes = showtimes.filter(movie__name__contains=search_form.cleaned_data['movie_name'])
        if search_form.cleaned_data['sale_is_open']:
            showtimes = showtimes.filter(status=ShowTime.SALE_OPEN)
        if search_form.cleaned_data['movie_length_min'] is not None:
            showtimes = showtimes.filter(movie__length__gte=search_form.cleaned_data['movie_length_min'])
        if search_form.cleaned_data['movie_length_max'] is not None:
            showtimes = showtimes.filter(movie__length__lte=search_form.cleaned_data['movie_length_max'])
        if search_form.cleaned_data['cinema'] is not None:
            showtimes = showtimes.filter(cinema=search_form.cleaned_data['cinema'])
        min_price, max_price = search_form.get_price_boundries()
        if min_price is not None:
            showtimes = showtimes.filter(price__gt=min_price)
        if max_price is not None:
            showtimes = showtimes.filter(price__lte=max_price)
    showtimes = showtimes.order_by('start_time')
    context = {
        'showtimes': showtimes,
        'search_form': search_form
    }
    return render(request, 'ticketing/showtime_list.html', context)

@login_required
def showtime_details(request, showtime_id):
    showtime = ShowTime.objects.get(pk=showtime_id)
    context = {
        'showtime': showtime
    }
    if request.method == 'POST':
        try:
            seat_count = int(request.POST['seat_count'])
            assert showtime.status == showtime.SALE_OPEN, 'not available yet'
            assert showtime.free_seats >= seat_count, 'there are\'nt enough free seats for this showtime'
            price = showtime.price * seat_count
            assert request.user.profile.spend(price), 'your deposit is not enough.'
            showtime.reserve_seats(seat_count)
            ticket = Ticket.objects.create(showtime=showtime, customer=request.user.profile, seat_count=seat_count)
        except Exception as e:
            context['error'] = str(e)
        else:
            return HttpResponseRedirect(reverse('ticketing:ticket_details', kwargs={'ticket_id': ticket.id}))
    return render(request, 'ticketing/showtime_details.html', context)

@login_required
def ticket_list(request):
    tickets = Ticket.objects.filter(customer=request.user.profile).order_by('-order_time')
    context = {
        'tickets': tickets
    }
    return render(request, 'ticketing/ticket_list.html', context)


@login_required
def ticket_details(request, ticket_id):
    ticket = Ticket.objects.get(pk=ticket_id)
    context = {
        'ticket': ticket
    }
    return render(request, 'ticketing/ticket_details.html', context)


def youtube_transcript(request):
    transcript_text = None
    error = None
    if request.method == 'POST':
        form = YouTubeTranscriptForm(request.POST)
        if form.is_valid():
            youtube_url = form.cleaned_data['youtube_url']
            try:
                transcript_text = fetch_transcript_text(youtube_url)
            except YouTubeTranscriptError as exc:
                error = str(exc)
        else:
            error = 'Please provide a valid YouTube link.'
    else:
        form = YouTubeTranscriptForm()

    context = {
        'form': form,
        'transcript_text': transcript_text,
        'error': error,
    }
    return render(request, 'ticketing/youtube_transcript.html', context)


def youtube_transcript_api(request):
    if request.method != 'GET':
        return JsonResponse(
            {'error': 'Only GET requests are supported.'},
            status=405,
        )

    youtube_url = request.GET.get('url')
    if not youtube_url:
        return JsonResponse(
            {'error': "Missing 'url' query parameter."},
            status=400,
        )

    try:
        transcript_text = fetch_transcript_text(youtube_url)
    except YouTubeTranscriptError as exc:
        return JsonResponse({'error': str(exc)}, status=400)

    return JsonResponse({'transcript': transcript_text})